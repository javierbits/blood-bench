// Entry point + parse_int command.
        .text
        .align 2

        .global main
main:
        stp x29, x30, [sp, #-48]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        mov x19, x0             // argc
        mov x20, x1             // argv
        cmp w19, #4
        b.lt main_usage
        ldr x0, [x20, #8]
        adrp x1, s_cmd_pi
        add x1, x1, :lo12:s_cmd_pi
        bl strcmp
        cbz w0, main_pi
        ldr x0, [x20, #8]
        adrp x1, s_cmd_json
        add x1, x1, :lo12:s_cmd_json
        bl strcmp
        cbz w0, main_json
        ldr x0, [x20, #8]
        adrp x1, s_cmd_sort
        add x1, x1, :lo12:s_cmd_sort
        bl strcmp
        cbz w0, main_sort
        ldr x0, [x20, #8]
        adrp x1, s_cmd_csv
        add x1, x1, :lo12:s_cmd_csv
        bl strcmp
        cbz w0, main_csv
        ldr x0, [x20, #8]
        adrp x1, s_cmd_http
        add x1, x1, :lo12:s_cmd_http
        bl strcmp
        cbz w0, main_http
main_usage:
        adrp x0, s_usage
        add x0, x0, :lo12:s_usage
        bl printf
        mov w0, #2
        b main_ret
main_pi:
        mov x0, x20
        bl cmd_parse_int
        b main_ret
main_json:
        mov x0, x20
        bl cmd_json
        b main_ret
main_sort:
        mov x0, x20
        bl cmd_sort
        b main_ret
main_csv:
        mov x0, x20
        bl cmd_csv
        b main_ret
main_http:
        mov x0, x20
        bl cmd_http
main_ret:
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #48
        ret

// cmd_parse_int(x0=argv)
        .global cmd_parse_int
cmd_parse_int:
        stp x29, x30, [sp, #-64]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        mov x19, x0
        ldr x0, [x19, #16]      // path
        mov x1, #1              // sentinel '\n'
        bl read_file
        mov x20, x0             // data
        mov x21, x1             // len
        ldr x0, [x19, #24]      // iters
        bl strtoull10
        mov x22, x0
        // warmup
        mov x0, x20
        mov x1, x21
        bl parse_pass
        // timed
        bl now_ns
        mov x23, x0
        mov x24, #0             // sum
        mov x19, #0             // iter
pi_loop:
        cmp x19, x22
        b.ge pi_done
        mov x0, x20
        mov x1, x21
        bl parse_pass
        add x24, x24, x0
        add x19, x19, #1
        b pi_loop
pi_done:
        bl now_ns
        sub x2, x0, x23
        adrp x0, fmt_pi
        add x0, x0, :lo12:fmt_pi
        mov x1, x22
        mov x3, x24
        bl printf
        mov x0, x20
        bl free
        mov w0, #0
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret

        .section .rodata
s_cmd_pi:     .asciz "parse_int"
s_cmd_json:   .asciz "json"
s_cmd_sort:   .asciz "sort"
s_cmd_csv:    .asciz "csv"
s_cmd_http:   .asciz "http"
s_usage:      .asciz "usage: bench <parse_int|json|sort|csv|http> ...\n"
fmt_pi:       .asciz "parse_int iters=%llu ns=%llu sum=%llu\n"
