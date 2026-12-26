// sort command: 16-bit LSD radix sort of n u64 values, 4 passes.
        .text
        .align 2

// radix_sort(x0=src, x1=dst, x2=n, x3=count) (4 passes; result back in src)
        .global radix_sort
radix_sort:
        stp x29, x30, [sp, #-64]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        mov x19, x0             // src
        mov x20, x1             // dst
        mov x21, x2             // n
        mov x22, x3             // count
        mov x23, #0             // shift
rs_pass:
        cmp x23, #64
        b.ge rs_done
        mov x0, x22
        mov w1, #0
        mov x2, #262144         // 65536 * 4
        bl memset
        // histogram
        mov x1, #0
rs_count:
        cmp x1, x21
        b.ge rs_count_done
        ldr x2, [x19, x1, lsl #3]
        lsr x2, x2, x23
        and x2, x2, #0xffff
        ldr w3, [x22, x2, lsl #2]
        add w3, w3, #1
        str w3, [x22, x2, lsl #2]
        add x1, x1, #1
        b rs_count
rs_count_done:
        // prefix sum
        mov x1, #0
        mov w4, #0
rs_pref:
        cmp x1, #65536
        b.ge rs_pref_done
        ldr w5, [x22, x1, lsl #2]
        str w4, [x22, x1, lsl #2]
        add w4, w4, w5
        add x1, x1, #1
        b rs_pref
rs_pref_done:
        // scatter
        mov x1, #0
rs_scat:
        cmp x1, x21
        b.ge rs_scat_done
        ldr x2, [x19, x1, lsl #3]
        lsr x3, x2, x23
        and x3, x3, #0xffff
        ldr w4, [x22, x3, lsl #2]
        str x2, [x20, x4, lsl #3]
        add w4, w4, #1
        str w4, [x22, x3, lsl #2]
        add x1, x1, #1
        b rs_scat
rs_scat_done:
        mov x4, x19
        mov x19, x20
        mov x20, x4
        add x23, x23, #16
        b rs_pass
rs_done:
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret

// cmd_sort(x0=argv)
        .global cmd_sort
cmd_sort:
        stp x29, x30, [sp, #-96]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        stp x27, x28, [sp, #80]
        mov x19, x0
        ldr x0, [x19, #16]      // n
        bl strtoull10
        mov x20, x0
        ldr x0, [x19, #24]      // iters
        bl strtoull10
        mov x21, x0
        lsl x19, x20, #3        // bytes
        mov x0, x19
        bl malloc
        mov x22, x0             // orig
        mov x0, x19
        bl malloc
        mov x23, x0             // work
        mov x0, x19
        bl malloc
        mov x24, x0             // tmp
        mov x0, #262144
        bl malloc
        mov x25, x0             // count
        // generate orig
        ldr x9, =0x9E3779B97F4A7C15
        mov x1, #0
cs_gen:
        cmp x1, x20
        b.ge cs_gen_done
        mov x2, x9
        eor x2, x2, x2, lsr #12
        eor x2, x2, x2, lsl #25
        eor x2, x2, x2, lsr #27
        mov x9, x2
        ldr x3, =0x2545F4914F6CDD1D
        mul x2, x2, x3
        str x2, [x22, x1, lsl #3]
        add x1, x1, #1
        b cs_gen
cs_gen_done:
        // warmup
        mov x0, x23
        mov x1, x22
        mov x2, x19
        bl memcpy
        mov x0, x23
        mov x1, x24
        mov x2, x20
        mov x3, x25
        bl radix_sort
        // timed loop
        mov x26, #0             // total ns
        mov x27, #0             // iter
cs_loop:
        cmp x27, x21
        b.ge cs_done
        mov x0, x23
        mov x1, x22
        mov x2, x19
        bl memcpy
        bl now_ns
        mov x28, x0
        mov x0, x23
        mov x1, x24
        mov x2, x20
        mov x3, x25
        bl radix_sort
        bl now_ns
        sub x0, x0, x28
        add x26, x26, x0
        add x27, x27, #1
        b cs_loop
cs_done:
        // FNV-1a over sorted work bytes
        ldr x9, =0xcbf29ce484222325
        ldr x10, =0x100000001b3
        mov x1, #0
cs_hash:
        cmp x1, x19
        b.ge cs_hash_done
        ldrb w2, [x23, x1]
        eor x9, x9, x2
        mul x9, x9, x10
        add x1, x1, #1
        b cs_hash
cs_hash_done:
        adrp x0, fmt_sort
        add x0, x0, :lo12:fmt_sort
        mov x1, x21
        mov x2, x26
        mov x3, x9
        bl printf
        mov x0, x22
        bl free
        mov x0, x23
        bl free
        mov x0, x24
        bl free
        mov x0, x25
        bl free
        mov w0, #0
        ldp x27, x28, [sp, #80]
        ldp x25, x26, [sp, #64]
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #96
        ret

        .section .rodata
fmt_sort:     .asciz "sort iters=%llu ns=%llu hash=%llu\n"
