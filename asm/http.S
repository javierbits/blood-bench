// http command: keep-alive HTTP/1.1 client over loopback.
        .text
        .align 2

// send_all(x0=fd, x1=buf, x2=len) -> w0=0 ok, -1 fail
send_all:
        stp x29, x30, [sp, #-48]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        mov w19, w0
        mov x20, x1
        mov x21, x2
        mov x22, #0
sa_loop:
        cmp x22, x21
        b.ge sa_ok
        mov w0, w19
        add x1, x20, x22
        sub x2, x21, x22
        mov x3, #0x4000         // MSG_NOSIGNAL
        bl send
        cmp x0, #0
        b.le sa_fail
        add x22, x22, x0
        b sa_loop
sa_ok:
        mov w0, #0
        b sa_ret
sa_fail:
        mov w0, #-1
sa_ret:
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #48
        ret

// find_header_end(x0=buf, x1=have) -> x0 = index one past "\r\n\r\n" or 0
find_header_end:
        cmp x1, #4
        b.lt fhe_none
        mov x2, #0
        sub x3, x1, #3
fhe_loop:
        cmp x2, x3
        b.ge fhe_none
        add x4, x0, x2
        ldrb w5, [x4]
        cmp w5, #13
        b.ne fhe_next
        ldrb w5, [x4, #1]
        cmp w5, #10
        b.ne fhe_next
        ldrb w5, [x4, #2]
        cmp w5, #13
        b.ne fhe_next
        ldrb w5, [x4, #3]
        cmp w5, #10
        b.ne fhe_next
        add x0, x2, #4
        ret
fhe_next:
        add x2, x2, #1
        b fhe_loop
fhe_none:
        mov x0, #0
        ret

// parse_content_length(x0=buf, x1=hdr_end) -> x0 = value or -1
parse_content_length:
        mov x2, #0              // pos
pcl_line:
        cmp x2, x1
        b.ge pcl_missing
        mov x3, x2              // line_end
pcl_eol:
        add x4, x3, #1
        cmp x4, x1
        b.ge pcl_eol_found
        add x5, x0, x3
        ldrb w6, [x5]
        cmp w6, #13
        b.ne pcl_eol_next
        ldrb w6, [x5, #1]
        cmp w6, #10
        b.eq pcl_eol_found
pcl_eol_next:
        add x3, x3, #1
        b pcl_eol
pcl_eol_found:
        sub x4, x3, x2
        cmp x4, #15
        b.lt pcl_next_line
        adrp x5, s_content_length
        add x5, x5, :lo12:s_content_length
        mov x6, #0
pcl_cmp:
        cmp x6, #15
        b.ge pcl_matched
        add x7, x0, x2
        ldrb w8, [x7, x6]
        cmp w8, #65
        b.lt pcl_cmp2
        cmp w8, #90
        b.gt pcl_cmp2
        add w8, w8, #32
pcl_cmp2:
        ldrb w9, [x5, x6]
        cmp w8, w9
        b.ne pcl_next_line
        add x6, x6, #1
        b pcl_cmp
pcl_matched:
        add x5, x2, #15
pcl_skip:
        cmp x5, x3
        b.ge pcl_digits
        add x6, x0, x5
        ldrb w7, [x6]
        cmp w7, #32
        b.eq pcl_skip_adv
        cmp w7, #9
        b.eq pcl_skip_adv
        b pcl_digits
pcl_skip_adv:
        add x5, x5, #1
        b pcl_skip
pcl_digits:
        mov x6, #0
pcl_digit_loop:
        cmp x5, x3
        b.ge pcl_done
        add x7, x0, x5
        ldrb w8, [x7]
        cmp w8, #48
        b.lt pcl_done
        cmp w8, #57
        b.gt pcl_done
        sub w8, w8, #48
        mov x9, #10
        madd x6, x6, x9, x8
        add x5, x5, #1
        b pcl_digit_loop
pcl_done:
        mov x0, x6
        ret
pcl_next_line:
        add x2, x3, #2
        cmp x2, x1
        b.le pcl_line
        mov x2, x1
        b pcl_line
pcl_missing:
        mov x0, #-1
        ret

// cmd_http(x0=argv)
        .global cmd_http
cmd_http:
        stp x29, x30, [sp, #-128]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        stp x27, x28, [sp, #80]
        mov x28, x0
        ldr x0, [x28, #16]      // port
        bl strtoull10
        mov x19, x0
        ldr x0, [x28, #24]      // n
        bl strtoull10
        mov x20, x0
        add x28, sp, #96        // sockaddr_in
        sub sp, sp, #4096       // receive buffer
        mov x0, #2              // AF_INET
        mov x1, #1              // SOCK_STREAM
        mov x2, #0
        bl socket
        cmp w0, #0
        b.lt ch_fail
        mov w21, w0             // fd
        mov w9, #1
        str w9, [x28, #16]
        mov w0, w21
        mov x1, #6              // IPPROTO_TCP
        mov x2, #1              // TCP_NODELAY
        add x3, x28, #16
        mov x4, #4
        bl setsockopt
        mov w10, #2
        strh w10, [x28]
        and x10, x19, #0xff
        lsl x10, x10, #8
        lsr x11, x19, #8
        and x11, x11, #0xff
        orr x10, x10, x11
        strh w10, [x28, #2]
        movz w10, #0x7f
        movk w10, #0x0100, lsl #16
        str w10, [x28, #4]
        str xzr, [x28, #8]
        mov w0, w21
        mov x1, x28
        mov x2, #16
        bl connect
        cbnz w0, ch_fail
        mov x22, #0             // have
        mov x23, #0             // ok
        mov x24, #0             // i
        mov x25, sp             // buf
        adrp x26, s_req
        add x26, x26, :lo12:s_req
        bl now_ns
        mov x27, x0             // t0
ch_req_loop:
        cmp x24, x20
        b.ge ch_loop_done
        mov w0, w21
        mov x1, x26
        mov x2, #35
        bl send_all
        cbnz w0, ch_loop_done
ch_inner:
        mov x0, x25
        mov x1, x22
        bl find_header_end
        cbz x0, ch_try_recv
        mov x28, x0             // hdr_end
        mov x0, x25
        mov x1, x28
        bl parse_content_length
        cmp x0, #0
        b.lt ch_loop_done
        add x9, x28, x0         // total
        cmp x22, x9
        b.lt ch_try_recv
        sub x28, x22, x9        // leftover
        cbz x28, ch_no_left
        add x0, x25, x9
        mov x1, x25
        mov x2, x28
        bl memmove
ch_no_left:
        mov x22, x28
        add x23, x23, #1
        add x24, x24, #1
        b ch_req_loop
ch_try_recv:
        cmp x22, #4096
        b.ge ch_loop_done
        mov w0, w21
        add x1, x25, x22
        mov x2, #4096
        sub x2, x2, x22
        mov x3, #0
        bl recv
        cmp x0, #0
        b.le ch_loop_done
        add x22, x22, x0
        b ch_inner
ch_loop_done:
        bl now_ns
        sub x2, x0, x27
        adrp x0, fmt_http
        add x0, x0, :lo12:fmt_http
        mov x1, x20
        mov x3, x23
        bl printf
        mov w0, w21
        bl close
        mov w0, #0
        b ch_ret
ch_fail:
        mov w0, #1
ch_ret:
        add sp, sp, #4096
        ldp x27, x28, [sp, #80]
        ldp x25, x26, [sp, #64]
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #128
        ret

        .section .rodata
s_content_length: .asciz "content-length:"
s_req:            .asciz "GET / HTTP/1.1\r\nHost: localhost\r\n\r\n"
fmt_http:         .asciz "http n=%llu ns=%llu ok=%llu\n"
