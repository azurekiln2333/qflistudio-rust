//! The child owns signal latching, deadline-aware fds and native diagnostic
//! capture. Next still owns authoritative process-tree termination and reap.

use std::io;
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd, RawFd};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

static CANCELLED: AtomicBool = AtomicBool::new(false);

extern "C" fn stop_signal(_: libc::c_int) { CANCELLED.store(true, Ordering::Relaxed); }

pub fn cancelled() -> bool { CANCELLED.load(Ordering::Relaxed) }

pub fn install_signals() -> io::Result<()> {
    for signal in [libc::SIGTERM, libc::SIGINT, libc::SIGPIPE] {
        let mut action = unsafe { std::mem::zeroed::<libc::sigaction>() };
        action.sa_sigaction = if signal == libc::SIGPIPE { libc::SIG_IGN } else { stop_signal as *const () as usize };
        unsafe { libc::sigemptyset(&mut action.sa_mask); }
        if unsafe { libc::sigaction(signal, &action, std::ptr::null_mut()) } != 0 { return Err(io::Error::last_os_error()); }
    }
    Ok(())
}

pub fn wait_fd(fd: RawFd, events: i16, deadline: Instant) -> io::Result<()> {
    wait_fd_policy(fd, events, deadline, false)
}

fn wait_fd_policy(fd: RawFd, events: i16, deadline: Instant, terminal: bool) -> io::Result<()> {
    loop {
        if cancelled() && !terminal { return Err(io::Error::new(io::ErrorKind::Interrupted, "cancelled")); }
        let remaining = deadline.checked_duration_since(Instant::now())
            .ok_or_else(|| io::Error::new(io::ErrorKind::TimedOut, "deadline exceeded"))?;
        let mut row = libc::pollfd { fd, events, revents: 0 };
        let timeout = remaining.min(Duration::from_millis(20)).as_millis().max(1) as i32;
        let result = unsafe { libc::poll(&mut row, 1, timeout) };
        if result < 0 {
            let error = io::Error::last_os_error();
            if error.kind() == io::ErrorKind::Interrupted { continue; }
            return Err(error);
        }
        if row.revents & (libc::POLLERR | libc::POLLNVAL) != 0 { return Err(io::Error::new(io::ErrorKind::BrokenPipe, "closed transport")); }
        if row.revents & (events | libc::POLLHUP) != 0 { return Ok(()); }
    }
}

pub fn duplicate(fd: RawFd) -> io::Result<OwnedFd> {
    let copy = unsafe { libc::fcntl(fd, libc::F_DUPFD_CLOEXEC, 3) };
    if copy < 0 { Err(io::Error::last_os_error()) } else { Ok(unsafe { OwnedFd::from_raw_fd(copy) }) }
}

pub fn nonblocking(fd: RawFd) -> io::Result<()> {
    let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
    if flags < 0 || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

pub fn write(fd: RawFd, bytes: &[u8], deadline: Instant, terminal: bool) -> io::Result<()> {
    let mut remaining = bytes;
    while !remaining.is_empty() {
        // Finish a started JSON frame before a cancellation terminal can follow
        // it. Both that frame and the terminal retain the original deadline.
        wait_fd_policy(fd, libc::POLLOUT, deadline, terminal || remaining.len() != bytes.len())?;
        let count = unsafe { libc::write(fd, remaining.as_ptr().cast(), remaining.len()) };
        if count < 0 {
            let error = io::Error::last_os_error();
            if matches!(error.kind(), io::ErrorKind::Interrupted | io::ErrorKind::WouldBlock) { continue; }
            return Err(error);
        }
        if count == 0 { return Err(io::Error::new(io::ErrorKind::WriteZero, "closed transport")); }
        remaining = &remaining[count as usize..];
    }
    Ok(())
}

struct Pipe { read: OwnedFd, eof: bool }

impl Pipe {
    fn create() -> io::Result<(Self, OwnedFd)> {
        let mut fds = [-1; 2];
        if unsafe { libc::pipe2(fds.as_mut_ptr(), libc::O_CLOEXEC) } != 0 { return Err(io::Error::last_os_error()); }
        let read = unsafe { OwnedFd::from_raw_fd(fds[0]) };
        let write = unsafe { OwnedFd::from_raw_fd(fds[1]) };
        nonblocking(read.as_raw_fd())?;
        Ok((Self { read, eof: false }, write))
    }
}

/// Raw fd1 and fd2 belong only to this disposable child. Poll them in the main
/// loop; no reader thread or unbounded queue can outlive session destruction.
pub struct Capture { pipes: [Pipe; 2], raw_stderr: OwnedFd, closed: bool }

impl Capture {
    pub fn start() -> io::Result<Self> {
        let raw_stderr = duplicate(2)?;
        let (stdout, write_stdout) = Pipe::create()?;
        let (stderr, write_stderr) = Pipe::create()?;
        if unsafe { libc::dup2(write_stdout.as_raw_fd(), 1) } < 0 { return Err(io::Error::last_os_error()); }
        if unsafe { libc::dup2(write_stderr.as_raw_fd(), 2) } < 0 {
            unsafe { libc::close(1); }
            return Err(io::Error::last_os_error());
        }
        Ok(Self { pipes: [stdout, stderr], raw_stderr, closed: false })
    }

    /// At most one bounded chunk per fd per iteration. The caller drains again
    /// after the native worker exits, including bytes produced by destroy.
    pub fn drain(&mut self, mut consume: impl FnMut(usize, &[u8])) -> io::Result<()> {
        for (index, pipe) in self.pipes.iter_mut().enumerate() {
            if pipe.eof { continue; }
            let mut bytes = [0u8; 8192];
            let count = unsafe { libc::read(pipe.read.as_raw_fd(), bytes.as_mut_ptr().cast(), bytes.len()) };
            if count == 0 { pipe.eof = true; }
            else if count > 0 { consume(index + 3, &bytes[..count as usize]); }
            else {
                let error = io::Error::last_os_error();
                if !matches!(error.kind(), io::ErrorKind::Interrupted | io::ErrorKind::WouldBlock) { return Err(error); }
            }
        }
        Ok(())
    }

    /// Call only after worker and every output/cancel/result/destroy call stop.
    /// Closing the child's writers permits an actual EOF drain, not a timeout
    /// guess. Raw process stderr is restored for fixed driver diagnostics.
    pub fn close_writers(&mut self) -> io::Result<()> {
        if !self.closed {
            unsafe { libc::close(1); }
            if unsafe { libc::dup2(self.raw_stderr.as_raw_fd(), 2) } < 0 { return Err(io::Error::last_os_error()); }
            self.closed = true;
        }
        Ok(())
    }

    pub fn drained(&self) -> bool { self.pipes.iter().all(|pipe| pipe.eof) }
}

impl Drop for Capture {
    fn drop(&mut self) { let _ = self.close_writers(); }
}

#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
mod tests {
    use super::*;

    #[test]
    fn cancellation_finishes_started_frame_with_the_original_deadline() {
        if std::env::var_os("QFLI_DRIVER_PARTIAL_FRAME_TEST_CHILD").is_none() {
            let status = std::process::Command::new(std::env::current_exe().unwrap())
                .args(["--exact", "process::tests::cancellation_finishes_started_frame_with_the_original_deadline"])
                .env("QFLI_DRIVER_PARTIAL_FRAME_TEST_CHILD", "1").status().unwrap();
            assert!(status.success());
            return;
        }
        assert_eq!(std::env::var("GITHUB_ACTIONS").as_deref(), Ok("true"));
        assert_eq!(std::env::var("RUNNER_ENVIRONMENT").as_deref(), Ok("github-hosted"));
        install_signals().unwrap();
        let (pipe, writer) = Pipe::create().unwrap();
        assert_eq!(unsafe { libc::fcntl(writer.as_raw_fd(), libc::F_SETPIPE_SZ, 4096) }, 4096);
        nonblocking(writer.as_raw_fd()).unwrap();
        let mut frame = vec![b'x'; 16_384];
        frame.push(b'\n');
        let deadline = Instant::now() + Duration::from_secs(5);
        let mut observed = Vec::new();
        std::thread::scope(|scope| {
            let frame = &frame;
            let worker = scope.spawn(move || write(writer.as_raw_fd(), frame, deadline, false));
            wait_fd_policy(pipe.read.as_raw_fd(), libc::POLLIN, deadline, true).unwrap();
            let mut chunk = [0u8; 4096];
            let count = unsafe { libc::read(pipe.read.as_raw_fd(), chunk.as_mut_ptr().cast(), chunk.len()) };
            assert!(count > 0 && (count as usize) < frame.len(), "fixture must observe an incomplete frame");
            observed.extend_from_slice(&chunk[..count as usize]);
            assert_eq!(unsafe { libc::raise(libc::SIGTERM) }, 0);
            assert!(cancelled());
            loop {
                wait_fd_policy(pipe.read.as_raw_fd(), libc::POLLIN, deadline, true).unwrap();
                let count = unsafe { libc::read(pipe.read.as_raw_fd(), chunk.as_mut_ptr().cast(), chunk.len()) };
                if count == 0 { break; }
                if count < 0 {
                    let error = io::Error::last_os_error();
                    assert!(matches!(error.kind(), io::ErrorKind::Interrupted | io::ErrorKind::WouldBlock));
                    continue;
                }
                observed.extend_from_slice(&chunk[..count as usize]);
            }
            worker.join().unwrap().unwrap();
        });
        assert_eq!(observed, frame);
    }
}
