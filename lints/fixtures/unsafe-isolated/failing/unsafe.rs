//! Failing fixture: an unsafe block and an unsafe fn outside platform/, with
//! no SAFETY invariant. PLAYBOOK_CLI_RUST.md §10.2.

pub fn read_raw(fd: i32) -> i32 {
    let mut value: i32 = 0;
    unsafe {
        std::ptr::read(&value as *const i32);
    }
    value
}

pub unsafe fn read_unaligned(ptr: *const u32) -> u32 {
    std::ptr::read_unaligned(ptr)
}
