
#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::os::unix::fs::PermissionsExt;
    use std::sync::atomic::{AtomicUsize, Ordering};

    static NEXT: AtomicUsize = AtomicUsize::new(0);
    struct Scratch(PathBuf);
    impl Scratch {
        fn new() -> Self {
            assert_eq!(std::env::var("GITHUB_ACTIONS").as_deref(), Ok("true"));
            assert_eq!(std::env::var("RUNNER_ENVIRONMENT").as_deref(), Ok("github-hosted"));
            let temporary = PathBuf::from(std::env::var_os("RUNNER_TEMP").expect("hosted scratch"));
            let path = temporary.join(format!("qfli-driver-paths-{}-{}", std::process::id(), NEXT.fetch_add(1, Ordering::Relaxed)));
            fs::create_dir(&path).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
            Self(path)
        }
        fn private_file(&self, name: &str, bytes: &[u8]) -> PathBuf {
            let path = self.0.join(name);
            fs::write(&path, bytes).unwrap();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
            path
        }
    }
    impl Drop for Scratch {
        fn drop(&mut self) {
            // Only test-owned runner scratch, never snapshot or source paths.
            for directory in [self.0.join("search"), self.0.clone()] {
                if directory.is_dir() { fs::set_permissions(directory, fs::Permissions::from_mode(0o700)).unwrap(); }
            }
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn request_reads_exact_private_file_and_rejects_wrong_modes_or_size() {
        let scratch = Scratch::new();
        let path = scratch.private_file("request.json", b"{\"private\":true}");
        assert_eq!(request(path.to_str().unwrap()).unwrap(), b"{\"private\":true}");
        fs::set_permissions(&path, fs::Permissions::from_mode(0o640)).unwrap();
        assert!(request(path.to_str().unwrap()).is_err());
        fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
        fs::set_permissions(&scratch.0, fs::Permissions::from_mode(0o750)).unwrap();
        assert!(request(path.to_str().unwrap()).is_err());
        fs::set_permissions(&scratch.0, fs::Permissions::from_mode(0o700)).unwrap();
        fs::write(&path, vec![b' '; REQUEST_MAX_BYTES + 1]).unwrap();
        assert!(request(path.to_str().unwrap()).is_err());
    }

    #[test]
    fn real_prepared_links_and_special_leaves_never_become_request_bytes() {
        let scratch = Scratch::new();
        let sentinel = scratch.private_file("sentinel", b"outside sentinel survives");
        let link = scratch.0.join("request.json");
        std::os::unix::fs::symlink(&sentinel, &link).unwrap();
        assert!(request(link.to_str().unwrap()).is_err());
        fs::remove_file(&link).unwrap();
        let fifo = CString::new(link.as_os_str().as_encoded_bytes()).unwrap();
        assert_eq!(unsafe { libc::mkfifo(fifo.as_ptr(), 0o600) }, 0);
        // O_NONBLOCK ensures this rejection does not wait for a FIFO writer.
        assert!(request(link.to_str().unwrap()).is_err());
        fs::remove_file(&link).unwrap();
        let socket = std::os::unix::net::UnixListener::bind(&link).unwrap();
        assert!(request(link.to_str().unwrap()).is_err());
        drop(socket);
        fs::remove_file(&link).unwrap();
        fs::create_dir(&link).unwrap();
        assert!(request(link.to_str().unwrap()).is_err());
        let ancestor = scratch.0.join("linked-parent");
        std::os::unix::fs::symlink(&scratch.0, &ancestor).unwrap();
        assert!(request(ancestor.join("sentinel").to_str().unwrap()).is_err());
        assert_eq!(fs::read(&sentinel).unwrap(), b"outside sentinel survives");
    }

    #[test]
    fn pinned_root_survives_name_replacement_without_reading_the_replacement() {
        let scratch = Scratch::new();
        let root = scratch.0.join("root");
        fs::create_dir(&root).unwrap();
        fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
        fs::write(root.join("entry.rs"), b"original bytes").unwrap();
        let directory = Directory::private(root.to_str().unwrap(), false).unwrap();
        let moved = scratch.0.join("moved-root");
        fs::rename(&root, &moved).unwrap();
        fs::create_dir(&root).unwrap();
        fs::write(root.join("entry.rs"), b"replacement must not be read").unwrap();
        let mut bytes = Vec::new();
        directory.regular("entry.rs", 1024, false).unwrap().read_to_end(&mut bytes).unwrap();
        assert_eq!(bytes, b"original bytes");
        assert!(directory.regular("../root/entry.rs", 1024, false).is_err());
        assert_eq!(fs::read(root.join("entry.rs")).unwrap(), b"replacement must not be read");
    }

    #[test]
    fn nonroot_search_only_ancestor_uses_path_descriptor_not_directory_read() {
        assert_ne!(unsafe { libc::geteuid() }, 0, "root would bypass permission negatives");
        let scratch = Scratch::new();
        let search = scratch.0.join("search");
        let owned = search.join("owned");
        fs::create_dir(&search).unwrap();
        fs::create_dir(&owned).unwrap();
        fs::set_permissions(&owned, fs::Permissions::from_mode(0o700)).unwrap();
        let path = owned.join("request.json");
        fs::write(&path, b"search-only ancestors are allowed").unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o600)).unwrap();
        fs::set_permissions(&search, fs::Permissions::from_mode(0o111)).unwrap();
        assert!(fs::read_dir(&search).is_err(), "fixture must really prohibit directory listing");
        assert_eq!(request(path.to_str().unwrap()).unwrap(), b"search-only ancestors are allowed");
    }
}
