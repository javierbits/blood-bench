// json command: recursive-descent DOM parser + compact serializer.
// Node (32 bytes): [0]=type, [8]=ptr/children, [16]=len/count.
// Types: 0 null, 1 false, 2 true, 3 number, 4 string, 5 array, 6 object.
        .bss
        .align 3
g_ctx:  .zero 32                // [0]=cur, [8]=arena, [16]=arena_end

        .text
        .align 2

        .global parse_value
parse_value:
        stp x29, x30, [sp, #-80]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        adrp x19, g_ctx
        add x19, x19, :lo12:g_ctx
        ldr x20, [x19]
pv_ws:
        ldrb w0, [x20]
        cmp w0, #32
        b.eq pv_ws_adv
        cmp w0, #10
        b.eq pv_ws_adv
        cmp w0, #13
        b.eq pv_ws_adv
        cmp w0, #9
        b.eq pv_ws_adv
        b pv_dispatch
pv_ws_adv:
        add x20, x20, #1
        b pv_ws
pv_dispatch:
        str x20, [x19]
        cmp w0, #123
        b.eq pv_object
        cmp w0, #91
        b.eq pv_array
        cmp w0, #34
        b.eq pv_string
        cmp w0, #116
        b.eq pv_true
        cmp w0, #102
        b.eq pv_false
        cmp w0, #110
        b.eq pv_null
        b pv_number

pv_null:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        str xzr, [x21]
        add x20, x20, #4
        str x20, [x19]
        mov x0, x21
        b pv_ret

pv_true:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        mov x2, #2
        str x2, [x21]
        add x20, x20, #4
        str x20, [x19]
        mov x0, x21
        b pv_ret

pv_false:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        mov x2, #1
        str x2, [x21]
        add x20, x20, #5
        str x20, [x19]
        mov x0, x21
        b pv_ret

pv_number:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        mov x2, #3
        str x2, [x21]
        mov x22, x20
pv_num_scan:
        ldrb w0, [x20]
        cmp w0, #44
        b.eq pv_num_end
        cmp w0, #93
        b.eq pv_num_end
        cmp w0, #125
        b.eq pv_num_end
        cmp w0, #32
        b.le pv_num_end
        add x20, x20, #1
        b pv_num_scan
pv_num_end:
        str x22, [x21, #8]
        sub x2, x20, x22
        str x2, [x21, #16]
        str x20, [x19]
        mov x0, x21
        b pv_ret

pv_string:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        mov x2, #4
        str x2, [x21]
        add x22, x20, #1
        mov x20, x22
pv_str_scan:
        ldrb w0, [x20]
        cmp w0, #34
        b.eq pv_str_end
        cmp w0, #92
        b.ne pv_str_next
        add x20, x20, #1
pv_str_next:
        add x20, x20, #1
        b pv_str_scan
pv_str_end:
        str x22, [x21, #8]
        sub x2, x20, x22
        str x2, [x21, #16]
        add x20, x20, #1
        str x20, [x19]
        mov x0, x21
        b pv_ret

pv_array:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        mov x2, #5
        str x2, [x21]
        add x20, x20, #1
        mov x2, #0
        mov x3, #0
        mov x4, #0
        mov x5, #0
        mov x6, x20
pv_arr_scan:
        ldrb w0, [x6]
        cbz w0, pv_arr_scan_done
        cbnz x4, pv_arr_in_str
        cmp w0, #34
        b.eq pv_arr_enter_str
        cmp w0, #123
        b.eq pv_arr_depth_inc
        cmp w0, #91
        b.eq pv_arr_depth_inc
        cmp w0, #125
        b.eq pv_arr_depth_dec
        cmp w0, #93
        b.eq pv_arr_close
        cmp w0, #44
        b.eq pv_arr_comma
        cmp w0, #32
        b.le pv_arr_next
        mov x5, #1
        b pv_arr_next
pv_arr_enter_str:
        mov x4, #1
        b pv_arr_next
pv_arr_in_str:
        cmp w0, #92
        b.eq pv_arr_str_esc
        cmp w0, #34
        b.eq pv_arr_str_exit
        b pv_arr_next
pv_arr_str_esc:
        add x6, x6, #1
        b pv_arr_next
pv_arr_str_exit:
        mov x4, #0
        b pv_arr_next
pv_arr_depth_inc:
        add x3, x3, #1
        b pv_arr_next
pv_arr_depth_dec:
        cbz x3, pv_arr_scan_done
        sub x3, x3, #1
        b pv_arr_next
pv_arr_comma:
        cbnz x3, pv_arr_next
        add x2, x2, #1
        mov x5, #1
        b pv_arr_next
pv_arr_close:
        cbz x3, pv_arr_scan_done
        sub x3, x3, #1
        b pv_arr_next
pv_arr_next:
        add x6, x6, #1
        b pv_arr_scan
pv_arr_scan_done:
        cbz x5, pv_arr_zero
        add x2, x2, #1
pv_arr_zero:
        mov x22, x2
        ldr x3, [x19, #8]
        add x4, x3, x22, lsl #3
        add x4, x4, #15
        and x4, x4, #-16
        str x4, [x19, #8]
        str x3, [x21, #8]
        str x22, [x21, #16]
        cbnz x22, pv_arr_parse
pv_arr_empty:
        ldrb w0, [x20]
        cmp w0, #93
        b.eq pv_arr_empty_done
        add x20, x20, #1
        b pv_arr_empty
pv_arr_empty_done:
        add x20, x20, #1
        str x20, [x19]
        mov x0, x21
        b pv_ret
pv_arr_parse:
        mov x23, #0
pv_arr_parse_loop:
        cmp x23, x22
        b.ge pv_arr_parse_done
        str x20, [x19]
        bl parse_value
        ldr x3, [x21, #8]
        str x0, [x3, x23, lsl #3]
        add x23, x23, #1
        ldr x20, [x19]
pv_arr_ws:
        ldrb w0, [x20]
        cmp w0, #32
        b.gt pv_arr_ws_done
        add x20, x20, #1
        b pv_arr_ws
pv_arr_ws_done:
        add x20, x20, #1
        b pv_arr_parse_loop
pv_arr_parse_done:
        str x20, [x19]
        mov x0, x21
        b pv_ret

pv_object:
        ldr x21, [x19, #8]
        add x2, x21, #32
        str x2, [x19, #8]
        mov x2, #6
        str x2, [x21]
        add x20, x20, #1
        mov x2, #0
        mov x3, #0
        mov x4, #0
        mov x6, x20
pv_obj_scan:
        ldrb w0, [x6]
        cbz w0, pv_obj_scan_done
        cbnz x4, pv_obj_in_str
        cmp w0, #34
        b.eq pv_obj_enter_str
        cmp w0, #123
        b.eq pv_obj_depth_inc
        cmp w0, #91
        b.eq pv_obj_depth_inc
        cmp w0, #125
        b.eq pv_obj_close
        cmp w0, #93
        b.eq pv_obj_depth_dec
        cmp w0, #58
        b.eq pv_obj_colon
        b pv_obj_next
pv_obj_enter_str:
        mov x4, #1
        b pv_obj_next
pv_obj_in_str:
        cmp w0, #92
        b.eq pv_obj_str_esc
        cmp w0, #34
        b.eq pv_obj_str_exit
        b pv_obj_next
pv_obj_str_esc:
        add x6, x6, #1
        b pv_obj_next
pv_obj_str_exit:
        mov x4, #0
        b pv_obj_next
pv_obj_depth_inc:
        add x3, x3, #1
        b pv_obj_next
pv_obj_depth_dec:
        cbz x3, pv_obj_scan_done
        sub x3, x3, #1
        b pv_obj_next
pv_obj_colon:
        cbnz x3, pv_obj_next
        add x2, x2, #1
        b pv_obj_next
pv_obj_close:
        cbz x3, pv_obj_scan_done
        sub x3, x3, #1
        b pv_obj_next
pv_obj_next:
        add x6, x6, #1
        b pv_obj_scan
pv_obj_scan_done:
        mov x22, x2
        ldr x3, [x19, #8]
        add x4, x3, x22, lsl #4
        add x4, x4, #15
        and x4, x4, #-16
        str x4, [x19, #8]
        str x3, [x21, #8]
        str x22, [x21, #16]
        cbnz x22, pv_obj_parse
pv_obj_empty:
        ldrb w0, [x20]
        cmp w0, #125
        b.eq pv_obj_empty_done
        add x20, x20, #1
        b pv_obj_empty
pv_obj_empty_done:
        add x20, x20, #1
        str x20, [x19]
        mov x0, x21
        b pv_ret
pv_obj_parse:
        mov x23, #0
pv_obj_parse_loop:
        cmp x23, x22
        b.ge pv_obj_parse_done
        str x20, [x19]
        bl parse_value
        ldr x3, [x21, #8]
        add x4, x3, x23, lsl #4
        str x0, [x4]
        ldr x20, [x19]
pv_obj_ws1:
        ldrb w0, [x20]
        cmp w0, #32
        b.gt pv_obj_ws1_done
        add x20, x20, #1
        b pv_obj_ws1
pv_obj_ws1_done:
        add x20, x20, #1
        str x20, [x19]
        bl parse_value
        ldr x3, [x21, #8]
        add x4, x3, x23, lsl #4
        str x0, [x4, #8]
        ldr x20, [x19]
pv_obj_ws2:
        ldrb w0, [x20]
        cmp w0, #32
        b.gt pv_obj_ws2_done
        add x20, x20, #1
        b pv_obj_ws2
pv_obj_ws2_done:
        add x20, x20, #1
        add x23, x23, #1
        b pv_obj_parse_loop
pv_obj_parse_done:
        str x20, [x19]
        mov x0, x21
pv_ret:
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #80
        ret

// write_value(x0=node, x1=out) -> x0 = new out pointer
        .global write_value
write_value:
        stp x29, x30, [sp, #-64]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        mov x19, x0
        mov x20, x1
        ldr x1, [x19]
        cmp x1, #0
        b.eq wv_null
        cmp x1, #1
        b.eq wv_false
        cmp x1, #2
        b.eq wv_true
        cmp x1, #3
        b.eq wv_raw
        cmp x1, #4
        b.eq wv_string
        cmp x1, #5
        b.eq wv_array
        b wv_object
wv_null:
        ldr w2, =0x6c6c756e
        str w2, [x20]
        add x20, x20, #4
        b wv_ret
wv_false:
        ldr w2, =0x736c6166
        str w2, [x20]
        mov w2, #101
        strb w2, [x20, #4]
        add x20, x20, #5
        b wv_ret
wv_true:
        ldr w2, =0x65757274
        str w2, [x20]
        add x20, x20, #4
        b wv_ret
wv_raw:
        ldr x0, [x19, #8]
        ldr x1, [x19, #16]
        mov x2, x20
        bl copy_bytes
        mov x20, x0
        b wv_ret
wv_string:
        mov w2, #34
        strb w2, [x20], #1
        ldr x0, [x19, #8]
        ldr x1, [x19, #16]
        mov x2, x20
        bl copy_bytes
        mov x20, x0
        mov w2, #34
        strb w2, [x20], #1
        b wv_ret
wv_array:
        mov w2, #91
        strb w2, [x20], #1
        ldr x21, [x19, #8]
        ldr x22, [x19, #16]
        mov x23, #0
wv_arr_loop:
        cmp x23, x22
        b.ge wv_arr_done
        cbz x23, wv_arr_val
        mov w2, #44
        strb w2, [x20], #1
wv_arr_val:
        ldr x0, [x21, x23, lsl #3]
        mov x1, x20
        bl write_value
        mov x20, x0
        add x23, x23, #1
        b wv_arr_loop
wv_arr_done:
        mov w2, #93
        strb w2, [x20], #1
        b wv_ret
wv_object:
        mov w2, #123
        strb w2, [x20], #1
        ldr x21, [x19, #8]
        ldr x22, [x19, #16]
        mov x23, #0
wv_obj_loop:
        cmp x23, x22
        b.ge wv_obj_done
        cbz x23, wv_obj_key
        mov w2, #44
        strb w2, [x20], #1
wv_obj_key:
        add x24, x21, x23, lsl #4
        ldr x0, [x24]
        mov x1, x20
        bl write_value
        mov x20, x0
        mov w2, #58
        strb w2, [x20], #1
        ldr x0, [x24, #8]
        mov x1, x20
        bl write_value
        mov x20, x0
        add x23, x23, #1
        b wv_obj_loop
wv_obj_done:
        mov w2, #125
        strb w2, [x20], #1
wv_ret:
        mov x0, x20
        ldp x23, x24, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret

// cmd_json(x0=argv)
        .global cmd_json
cmd_json:
        stp x29, x30, [sp, #-128]!
        mov x29, sp
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        stp x23, x24, [sp, #48]
        stp x25, x26, [sp, #64]
        stp x27, x28, [sp, #80]
        mov x28, x0
        ldr x0, [x28, #16]
        mov x1, #0              // NUL terminator
        bl read_file
        mov x19, x0             // data
        mov x20, x1             // len
        ldr x0, [x28, #24]
        bl strtoull10
        mov x21, x0             // iters
        movz x0, #0x400, lsl #16 // 64 MB arena
        bl malloc
        mov x22, x0
        mov x0, x20
        lsl x0, x0, #1
        add x0, x0, #1024
        bl malloc
        mov x23, x0             // out
        adrp x9, g_ctx
        add x9, x9, :lo12:g_ctx
        movz x10, #0x400, lsl #16
        add x10, x22, x10
        str x10, [x9, #16]
        // warmup
        str x22, [x9, #8]
        str x19, [x9, #0]
        bl parse_value
        mov x1, x23
        bl write_value
        mov x24, #0             // parse_ns
        mov x25, #0             // write_ns
        mov x26, #0             // iter
cj_loop:
        cmp x26, x21
        b.ge cj_done
        adrp x9, g_ctx
        add x9, x9, :lo12:g_ctx
        str x22, [x9, #8]
        str x19, [x9, #0]
        bl now_ns
        mov x28, x0
        bl parse_value
        mov x27, x0
        bl now_ns
        sub x1, x0, x28
        add x24, x24, x1
        mov x28, x0
        mov x0, x27
        mov x1, x23
        bl write_value
        mov x27, x0
        bl now_ns
        sub x1, x0, x28
        add x25, x25, x1
        sub x28, x27, x23       // last out_len
        add x26, x26, #1
        b cj_loop
cj_done:
        ldr x9, =0xcbf29ce484222325
        ldr x10, =0x100000001b3
        mov x1, #0
cj_hash:
        cmp x1, x28
        b.ge cj_hash_done
        ldrb w2, [x23, x1]
        eor x9, x9, x2
        mul x9, x9, x10
        add x1, x1, #1
        b cj_hash
cj_hash_done:
        adrp x0, fmt_json
        add x0, x0, :lo12:fmt_json
        mov x1, x21
        mov x2, x24
        mov x3, x25
        mov x4, x28
        mov x5, x9
        bl printf
        mov x0, x22
        bl free
        mov x0, x23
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
fmt_json:     .asciz "json iters=%llu parse_ns=%llu write_ns=%llu out_len=%llu fnv=%llu\n"
