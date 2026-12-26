// Common AArch64 helpers for the benchmark suite.
        .text
        .align 2

// read_file(x0=path, x1=sentinel_kind) -> x0=buf, x1=len
// sentinel_kind: 0 = NUL terminator, 1 = '\n' terminator
        .global read_file
read_file:
        stp x29, x30, [sp, #-64]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        mov x19, x0             // path
        mov x20, x1             // sentinel kind
        mov x0, x19
        mov x1, #0              // O_RDONLY
        mov x2, #0
        bl open
        cmp w0, #0
        b.lt rf_fail
        mov w21, w0             // fd
        mov w0, w21
        mov x1, #0
        mov x2, #2              // SEEK_END
        bl lseek
        mov x22, x0             // size
        mov w0, w21
        mov x1, #0
        mov x2, #0              // SEEK_SET
        bl lseek
        add x0, x22, #16
        bl malloc
        mov x23, x0             // buf
        mov x24, x22            // remaining
        mov x3, x23             // ptr
rf_read_loop:
        cbz x24, rf_read_done
        mov w0, w21
        mov x1, x3
        mov x2, x24
        bl read
        cmp x0, #0
        b.le rf_read_done
        add x3, x3, x0
        sub x24, x24, x0
        b rf_read_loop
rf_read_done:
        mov w0, w21
        bl close
        cbnz x20, rf_sent_nl
        strb wzr, [x23, x22]
        b rf_ok
rf_sent_nl:
        mov w0, #10
        strb w0, [x23, x22]
rf_ok:
        mov x0, x23
        mov x1, x22
        b rf_ret
rf_fail:
        mov x0, #0
        mov x1, #0
rf_ret:
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret

// now_ns() -> x0 = CLOCK_MONOTONIC nanoseconds
        .global now_ns
now_ns:
        stp x29, x30, [sp, #-48]!
        mov x29, sp
        mov x0, #1              // CLOCK_MONOTONIC
        add x1, sp, #16
        bl clock_gettime
        ldr x0, [sp, #16]
        ldr x1, [sp, #24]
        ldr x2, =1000000000
        mul x0, x0, x2
        add x0, x0, x1
        ldp x29, x30, [sp], #48
        ret

// copy_bytes(x0=src, x1=len, x2=dst) -> x0 = new dst
        .global copy_bytes
copy_bytes:
        mov x3, x2
cb_loop:
        cbz x1, cb_done
        ldrb w4, [x0], #1
        strb w4, [x3], #1
        sub x1, x1, #1
        b cb_loop
cb_done:
        mov x0, x3
        ret

// parse_pass(x0=data, x1=len) -> x0 = sum of decimal ints
        .global parse_pass
parse_pass:
        add x2, x0, x1          // end
        mov x3, #0              // sum
        mov x4, x0              // p
pp_loop:
        cmp x4, x2
        b.ge pp_done
        mov x5, #0              // v
pp_inner:
        ldrb w6, [x4]
        add x4, x4, #1
        cmp w6, #10
        b.eq pp_inner_done
        sub w6, w6, #48
        mov x7, #10
        madd x5, x5, x7, x6
        b pp_inner
pp_inner_done:
        add x3, x3, x5
        b pp_loop
pp_done:
        mov x0, x3
        ret

// strtoull10(x0=str) -> x0 = u64
        .global strtoull10
strtoull10:
        mov x1, #0
        mov x2, #10
        b strtoull
