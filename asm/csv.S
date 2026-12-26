// csv command: 1BRC-style aggregation with a custom open-addressing table.
        .text
        .align 2

// hash_bytes(x0=ptr, x1=len) -> x0=hash
        .global hash_bytes
hash_bytes:
        ldr x2, =0x9E3779B97F4A7C15
        eor x2, x2, x1
        cmp x1, #8
        b.lt hb_short
        ldr x3, [x0]
        add x4, x0, x1
        ldr x4, [x4, #-8]
        ldr x5, =0x9E3779B97F4A7C15
        mul x3, x3, x5
        eor x2, x2, x3
        eor x2, x2, x2, lsr #29
        ldr x5, =0xBF58476D1CE4E5B9
        mul x2, x2, x5
        eor x2, x2, x4
        b hb_finish
hb_short:
        mov x3, #0
        ldr x5, =0x100000001b3
hb_loop:
        cmp x3, x1
        b.ge hb_finish
        ldrb w4, [x0, x3]
        eor x2, x2, x4
        mul x2, x2, x5
        add x3, x3, #1
        b hb_loop
hb_finish:
        eor x2, x2, x2, lsr #32
        ldr x5, =0xD6E8FEB86659FD93
        mul x2, x2, x5
        eor x2, x2, x2, lsr #32
        mov x0, x2
        ret

// name_eq(x0=a, x1=b, x2=n) -> w0=1 if equal
        .global name_eq
name_eq:
        cmp x2, #8
        b.lt ne_short
        ldr x3, [x0]
        ldr x4, [x1]
        add x5, x0, x2
        ldr x5, [x5, #-8]
        add x6, x1, x2
        ldr x6, [x6, #-8]
        eor x3, x3, x4
        eor x5, x5, x6
        orr x3, x3, x5
        cmp x3, #0
        cset w0, eq
        ret
ne_short:
        mov x3, #0
ne_loop:
        cmp x3, x2
        b.ge ne_yes
        ldrb w4, [x0, x3]
        ldrb w5, [x1, x3]
        cmp w4, w5
        b.ne ne_no
        add x3, x3, #1
        b ne_loop
ne_yes:
        mov w0, #1
        ret
ne_no:
        mov w0, #0
        ret

// table_grow(x0=table*): slots at +0, cap at +8, used at +16
        .global table_grow
table_grow:
        stp x29, x30, [sp, #-80]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        mov x19, x0
        ldr x20, [x19, #8]      // old cap
        ldr x21, [x19]          // old slots
        lsl x22, x20, #1        // new cap
        str x22, [x19, #8]
        mov x0, x22
        mov x1, #40
        bl calloc
        mov x23, x0
        str x0, [x19]
        sub x24, x22, #1        // mask
        mov x25, #0             // i
tg_loop:
        cmp x25, x20
        b.ge tg_done
        mov x9, #40
        mul x9, x25, x9
        add x26, x21, x9        // old slot
        ldr x4, [x26]
        cbz x4, tg_next
        ldr w5, [x26, #8]
        mov x0, x4
        mov x1, x5
        bl hash_bytes
        and x6, x0, x24
tg_probe:
        mov x9, #40
        mul x10, x6, x9
        add x10, x23, x10       // new slot
        ldr x11, [x10]
        cbz x11, tg_insert
        add x6, x6, #1
        and x6, x6, x24
        b tg_probe
tg_insert:
        ldr x9, [x26]
        str x9, [x10]
        ldr x9, [x26, #8]
        str x9, [x10, #8]
        ldr x9, [x26, #16]
        str x9, [x10, #16]
        ldr x9, [x26, #24]
        str x9, [x10, #24]
        ldr x9, [x26, #32]
        str x9, [x10, #32]
tg_next:
        add x25, x25, #1
        b tg_loop
tg_done:
        mov x0, x21
        bl free
        ldp x25, x26, [sp, #64]
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #80
        ret

// table_get_or_add(x0=table*, x1=name, x2=nlen, x3=val)
        .global table_get_or_add
table_get_or_add:
        stp x29, x30, [sp, #-80]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        mov x19, x0
        mov x20, x1
        mov x21, x2
        mov x22, x3
        ldr x9, [x19, #16]
        add x9, x9, #1
        mov x10, #10
        mul x9, x9, x10
        ldr x10, [x19, #8]
        mov x11, #7
        mul x10, x10, x11
        cmp x9, x10
        b.lt tga_no_grow
        mov x0, x19
        bl table_grow
tga_no_grow:
        ldr x23, [x19, #8]
        sub x23, x23, #1
        mov x0, x20
        mov x1, x21
        bl hash_bytes
        and x24, x0, x23
tga_probe:
        ldr x9, [x19]
        mov x10, #40
        mul x11, x24, x10
        add x25, x9, x11
        ldr x12, [x25]
        cbz x12, tga_insert
        ldr w13, [x25, #8]
        cmp w13, w21
        b.ne tga_next
        mov x0, x12
        mov x1, x20
        mov x2, x21
        bl name_eq
        cbz w0, tga_next
        ldr x9, [x25, #16]
        add x9, x9, #1
        str x9, [x25, #16]
        ldr x9, [x25, #24]
        add x9, x9, x22
        str x9, [x25, #24]
        ldrsw x9, [x25, #32]
        cmp x22, x9
        b.ge tga_max
        str w22, [x25, #32]
tga_max:
        ldrsw x9, [x25, #36]
        cmp x22, x9
        b.le tga_done
        str w22, [x25, #36]
        b tga_done
tga_next:
        add x24, x24, #1
        and x24, x24, x23
        b tga_probe
tga_insert:
        str x20, [x25]
        str w21, [x25, #8]
        str wzr, [x25, #12]
        mov x9, #1
        str x9, [x25, #16]
        str x22, [x25, #24]
        str w22, [x25, #32]
        str w22, [x25, #36]
        ldr x9, [x19, #16]
        add x9, x9, #1
        str x9, [x19, #16]
tga_done:
        ldp x25, x26, [sp, #64]
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #80
        ret

// csv_scan(x0=data, x1=len, x2=table*)
        .global csv_scan
csv_scan:
        stp x29, x30, [sp, #-80]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        mov x19, x0
        add x20, x0, x1
        mov x21, x2
cs_scan_loop:
        cmp x19, x20
        b.ge cs_scan_done
        mov x22, x19            // name
cs_semi:
        ldrb w0, [x19]
        cmp w0, #59             // ';'
        b.eq cs_semi_found
        add x19, x19, #1
        b cs_semi
cs_semi_found:
        mov x23, x19            // semi
        add x19, x19, #1
        mov x24, #0             // neg
        ldrb w0, [x19]
        cmp w0, #45             // '-'
        b.ne cs_no_neg
        mov x24, #1
        add x19, x19, #1
cs_no_neg:
        mov x25, #0             // ip
cs_ip:
        ldrb w0, [x19]
        cmp w0, #48
        b.lt cs_ip_done
        cmp w0, #57
        b.gt cs_ip_done
        sub w0, w0, #48
        mov x1, #10
        madd x25, x25, x1, x0
        add x19, x19, #1
        b cs_ip
cs_ip_done:
        mov x26, #0             // frac
        ldrb w0, [x19]
        cmp w0, #46             // '.'
        b.ne cs_no_dot
        add x19, x19, #1
        ldrb w0, [x19]
        sub w26, w0, #48
        add x19, x19, #1
cs_no_dot:
cs_nl:
        ldrb w0, [x19]
        cmp w0, #10
        b.eq cs_nl_found
        add x19, x19, #1
        b cs_nl
cs_nl_found:
        mov x1, #10
        madd x25, x25, x1, x26
        cbz x24, cs_pos
        neg x25, x25
cs_pos:
        mov x0, x21
        mov x1, x22
        sub x2, x23, x22
        mov x3, x25
        bl table_get_or_add
        add x19, x19, #1
        b cs_scan_loop
cs_scan_done:
        ldp x25, x26, [sp, #64]
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #80
        ret

// cmd_csv(x0=argv)
        .global cmd_csv
cmd_csv:
        stp x29, x30, [sp, #-128]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        stp x27, x28, [sp, #80]
        mov x28, x0
        ldr x0, [x28, #16]
        mov x1, #1              // sentinel '\n'
        bl read_file
        mov x19, x0             // data
        mov x20, x1             // len
        ldr x0, [x28, #24]
        bl strtoull10
        mov x21, x0             // iters
        add x22, sp, #96        // table struct
        mov x0, #1024
        mov x1, #40
        bl calloc
        str x0, [x22]
        mov x9, #1024
        str x9, [x22, #8]
        str xzr, [x22, #16]
        // warmup
        mov x0, x19
        mov x1, x20
        mov x2, x22
        bl csv_scan
        mov x24, #0             // total ns
        mov x23, #0             // iter
cc_loop:
        cmp x23, x21
        b.ge cc_done
        ldr x0, [x22]
        mov w1, #0
        ldr x2, [x22, #8]
        mov x3, #40
        mul x2, x2, x3
        bl memset
        str xzr, [x22, #16]
        bl now_ns
        mov x25, x0
        mov x0, x19
        mov x1, x20
        mov x2, x22
        bl csv_scan
        bl now_ns
        sub x0, x0, x25
        add x24, x24, x0
        add x23, x23, #1
        b cc_loop
cc_done:
        mov x25, #0             // sum_min
        mov x26, #0             // sum_max
        mov x27, #0             // sum_sum
        mov x28, #0             // sum_count
        mov x9, #0              // stations
        mov x10, #0             // i
        ldr x11, [x22]
        ldr x12, [x22, #8]
cc_chk:
        cmp x10, x12
        b.ge cc_chk_done
        mov x13, #40
        mul x13, x13, x10
        add x13, x11, x13
        ldr x14, [x13]
        cbz x14, cc_chk_next
        add x9, x9, #1
        ldrsw x14, [x13, #32]
        add x25, x25, x14
        ldrsw x14, [x13, #36]
        add x26, x26, x14
        ldr x14, [x13, #24]
        add x27, x27, x14
        ldr x14, [x13, #16]
        add x28, x28, x14
cc_chk_next:
        add x10, x10, #1
        b cc_chk
cc_chk_done:
        adrp x0, fmt_csv
        add x0, x0, :lo12:fmt_csv
        mov x1, x21
        mov x2, x24
        mov x3, x9
        mov x4, x25
        mov x5, x26
        mov x6, x27
        mov x7, x28
        bl printf
        ldr x0, [x22]
        bl free
        mov x0, x19
        bl free
        mov w0, #0
        ldp x27, x28, [sp, #80]
        ldp x25, x26, [sp, #64]
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #128
        ret

        .section .rodata
fmt_csv:      .asciz "csv iters=%llu ns=%llu stations=%llu sum_min=%lld sum_max=%lld sum_sum=%lld sum_count=%llu\n"
