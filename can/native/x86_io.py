"""Console input and files for programs built for Linux (decision 0150).

The rules and error texts are those of `can/filesystem.py`: only plain files inside one directory, no absolute
paths, no `..`, no symbolic links. Paths are walked one component at a time with openat and O_NOFOLLOW."""
from __future__ import annotations

EOF = "Girdi sonuna ulaşıldı (EOF)."
INPUT_BAD = "Girdi geçerli UTF-8 metni değil."
MAX_FILE_BYTES = 4_000_000          # SecurityPolicy().max_string_chars * 4
MAX_ITEMS = 10_000
MESSAGES = {
    "EOF": EOF, "INPUT_BAD": INPUT_BAD,
    "PATH_BAD": "Dosya yolu boş veya geçersiz.",
    "PATH_ABSOLUTE": "Mutlak veya sürücü belirten yollar yasak.",
    "PATH_OUTSIDE": "Sandbox dışına çıkış (..) engellendi.",
    "LINK": "Sembolik bağlantılar üzerinden dosya erişimi yasak.",
    "MISSING": "Dosya veya dizin bulunamadı.",
    "READ_KIND": "Yalnızca normal dosyalar okunabilir.",
    "READ_LINKS": "Yalnızca tek bağlantılı normal dosyalar okunabilir.",
    "READ_FAILED": "Dosya okunamadı.",
    "TOO_BIG": "Dosya boyutu güvenlik sınırını aştı.",
    "FILE_BAD": "Dosya geçerli UTF-8 metni değil.",
    "NO_FOLDER": "Hedef klasör mevcut değil; CAN klasörleri kendiliğinden oluşturmaz.",
    "WRITE_KIND": "Hedef normal bir dosya değil.",
    "WRITE_LINKS": "Yalnızca tek bağlantılı normal dosyalara yazılabilir.",
    "WRITE_FAILED": "Dosya yazılamadı.",
    "NOT_FOLDER": "Dizin listelenemedi: hedef bir klasör değil.",
    "LIST_FULL": "Dizin girdisi sayısı güvenlik sınırını aştı.",
    "LIST_FAILED": "Dizin okunamadı.",
}
CAPABILITY = {"console.read": "console.read", "fs.read": "filesystem.read", "fs.exists": "filesystem.read",
              "fs.write": "filesystem.write", "fs.list": "filesystem.list"}


def emit(fn, ins):
    """The call for one system call of the compiled function `fn`."""
    o, name = ins.operands, ins.operands[0].name
    if name == "console.prompt":
        fn.load(o[1]); fn.e("lea esi, [eax+8]"); fn.e("mov ecx, [eax]"); fn.e("call __write")
        return
    if name == "console.read":
        fn.gen.need("input"); fn.e("call __read_line")
    else:
        fn.gen.need("files")
        if name == "fs.list":
            fn.gen.need("heap")
            if len(o) > 1: fn.load(o[1])
            else: fn.e(f"mov eax, {fn.gen.strings.label('')}")
        elif name == "fs.write":
            fn.load(o[2], "edi", "edx"); fn.load(o[1])
        else:
            fn.load(o[1])
        fn.e("mov esi, eax"); fn.e(f"call __{name.replace('.', '_')}")
    if ins.result is not None:
        fn.e("xor edx, edx"); fn.store(ins.result)


INPUT = r"""
__in_byte:                       ; -> eax = the next byte of the input, -1 at its end (keeps esi, edi)
    mov ecx, [in_at]
    cmp ecx, [in_count]
    jb .have
.again:
    mov eax, 3
    xor ebx, ebx
    mov ecx, in_buffer
    mov edx, 4096
    int 0x80
    cmp eax, -4                  ; EINTR
    je .again
    mov dword [in_at], 0
    mov dword [in_count], 0
    test eax, eax
    jle .end
    mov [in_count], eax
    xor ecx, ecx
.have:
    movzx eax, byte [in_buffer+ecx]
    inc ecx
    mov [in_at], ecx
    ret
.end:
    mov eax, -1
    ret

__read_line:                     ; -> eax = one line of the input as a text, without its line break (\n, \r or \r\n)
    mov edi, [heap_ptr]
    add edi, 8
.next:
    call __in_byte
    cmp dword [in_skip], 0
    je .take
    mov dword [in_skip], 0
    cmp eax, 10                  ; the \n of the \r\n that ended the line before
    je .next
.take:
    cmp eax, -1
    je .end
    cmp eax, 10
    je .made
    cmp eax, 13
    je .return
    cmp edi, [heap_end]
    jae __alloc.oom
    mov [edi], al
    inc edi
    jmp .next
.return:
    mov dword [in_skip], 1
    jmp .made
.end:
    mov eax, [heap_ptr]
    add eax, 8
    cmp edi, eax
    jne .made
    mov eax, @EOF@
    jmp __trap
.made:
    mov esi, [heap_ptr]
    add esi, 8
    mov ecx, edi
    sub ecx, esi
    jmp __input_text             ; the bytes already stand where the new text goes
"""

FILES = r"""
__close:                         ; ebx = descriptor (keeps the rest)
    push eax
    mov eax, 6
    int 0x80
    pop eax
    ret

__open_root:                     ; -> eax = descriptor of the program's directory, made when it is not there
    mov eax, 5
    mov ebx, sandbox
    mov ecx, 0x90000             ; O_DIRECTORY | O_CLOEXEC
    xor edx, edx
    int 0x80
    test eax, eax
    jns .open
    mov eax, 39                  ; mkdir
    mov ebx, sandbox
    mov ecx, 0777o
    int 0x80
    mov eax, 5
    mov ebx, sandbox
    mov ecx, 0x90000
    xor edx, edx
    int 0x80
    test eax, eax
    jns .open
    mov eax, @MISSING@
    jmp __trap
.open:
    ret

__walk:                          ; esi = path text -> eax = descriptor of the directory it is in, its last name in path_name;
                                 ; eax = -1: a directory on the way is not there
    mov ecx, [esi]
    lea edi, [esi+8]
    test ecx, ecx
    jz .bad
    xor eax, eax
    push edi
    repne scasb                  ; a NUL byte
    pop edi
    je .bad
    mov ecx, [esi]
    lea esi, [edi+ecx]           ; edi = at, esi = end
    cmp byte [edi], '/'
    je .absolute
    cmp ecx, 2
    jb .relative
    cmp byte [edi], '\'
    jne .drive
    cmp byte [edi+1], '\'
    je .absolute
    cmp byte [edi+1], '/'
    je .absolute
.drive:                          ; any one character and a colon
    lea ecx, [edi+1]
.lead:
    cmp ecx, esi
    jae .relative
    mov al, [ecx]
    and al, 0xC0
    cmp al, 0x80
    jne .second
    inc ecx
    jmp .lead
.second:
    cmp byte [ecx], ':'
    je .absolute
.relative:
    push edi                     ; first look at all the names: none may be `..` and there must be one
    xor edx, edx
.look:
    call .name
    test ecx, ecx
    jz .looked
    cmp ecx, 255                 ; longer than any file name
    ja .bad
    inc edx
    cmp ecx, 2
    jne .look
    cmp word [ebx], '..'
    jne .look
    jmp .outside
.looked:
    pop edi
    test edx, edx
    jz .outside
    call __open_root
    mov [path_fd], eax
    call .name
.step:                           ; ebx = a name, ecx = its length: copied to path_name
    push esi
    push edi
    mov esi, ebx
    mov edi, path_name
    rep movsb
    mov byte [edi], 0
    pop edi
    pop esi
    push esi
    mov eax, 305                 ; readlinkat works only on a symbolic link
    mov ebx, [path_fd]
    mov ecx, path_name
    mov edx, path_link
    mov esi, 1
    int 0x80
    pop esi
    test eax, eax
    jns .link
    call .name
    test ecx, ecx
    jz .last
    push ebx
    push ecx
    mov eax, 295                 ; openat
    mov ebx, [path_fd]
    mov ecx, path_name
    mov edx, 0x2B0000            ; O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC
    int 0x80
    mov ebx, [path_fd]
    call __close
    mov [path_fd], eax
    pop ecx
    pop ebx
    test eax, eax
    jns .step
    mov eax, -1
    ret
.last:
    mov eax, [path_fd]
    ret
.name:                           ; edi = at, esi = end -> ebx = the next name, ecx = its length (0: no more); edi moves on
    cmp edi, esi
    jae .none
    mov al, [edi]
    cmp al, '/'
    je .separator
    cmp al, '\'
    je .separator
    mov ebx, edi
.more:
    inc edi
    cmp edi, esi
    jae .ended
    mov al, [edi]
    cmp al, '/'
    je .ended
    cmp al, '\'
    jne .more
.ended:
    mov ecx, edi
    sub ecx, ebx
    cmp ecx, 1
    jne .found
    cmp byte [ebx], '.'
    je .name
.found:
    ret
.separator:
    inc edi
    jmp .name
.none:
    xor ecx, ecx
    ret
.bad:
    mov eax, @PATH_BAD@
    jmp __trap
.absolute:
    mov eax, @PATH_ABSOLUTE@
    jmp __trap
.outside:
    mov eax, @PATH_OUTSIDE@
    jmp __trap
.link:
    mov eax, @LINK@
    jmp __trap

__stat:                          ; eax = directory -> file_stat of path_name in it, eax = 0 when it is there (keeps the descriptor in path_fd)
    mov ebx, eax
    mov eax, 300                 ; fstatat64
    mov ecx, path_name
    mov edx, file_stat
    mov esi, 0x100               ; AT_SYMLINK_NOFOLLOW
    int 0x80
    ret

__kind:                          ; -> eax = the kind of file in file_stat
    mov eax, [file_stat+16]
    and eax, 0xF000
    ret

__plain:                         ; ebx = open file -> equal when it is a plain file with one name (keeps ebx)
    mov eax, 197                 ; fstat64
    mov ecx, file_stat
    int 0x80
    call __kind
    cmp eax, 0x8000
    jne .no
    cmp dword [file_stat+20], 2
    jae .no
    cmp eax, eax
    ret
.no:
    or eax, 1                    ; not equal, also after a link count of exactly 2
    ret

__fs_exists:                     ; esi = path -> eax = 1 when a plain file is there
    call __walk
    cmp eax, -1
    je .no
    call __stat
    mov ebx, [path_fd]
    call __close
    test eax, eax
    jnz .no
    call __kind
    cmp eax, 0x8000
    jne .no
    mov eax, 1
    ret
.no:
    xor eax, eax
    ret

__fs_read:                       ; esi = path -> eax = what the file holds, as a text
    call __walk
    cmp eax, -1
    je .missing
    call __stat
    test eax, eax
    jnz .missing
    call __kind
    cmp eax, 0x8000
    jne .kind
    mov eax, 295
    mov ebx, [path_fd]
    mov ecx, path_name
    mov edx, 0xA8800             ; O_NONBLOCK | O_NOFOLLOW | O_LARGEFILE | O_CLOEXEC
    int 0x80
    mov ebx, [path_fd]
    call __close
    test eax, eax
    js .failed
    mov ebx, eax
    call __plain
    jne .links
    mov edi, [heap_ptr]
    add edi, 8
.more:
    mov edx, [heap_ptr]
    add edx, 8 + @MAX_FILE_BYTES@ + 1
    cmp edx, [heap_end]
    jbe .room
    mov edx, [heap_end]
.room:
    sub edx, edi
    jbe .full
    mov eax, 3
    mov ecx, edi
    int 0x80
    cmp eax, -4
    je .more
    test eax, eax
    js .failed
    jz .done
    add edi, eax
    jmp .more
.full:
    mov eax, edi
    sub eax, [heap_ptr]
    cmp eax, 8 + @MAX_FILE_BYTES@
    ja .big
    jmp __alloc.oom
.done:
    call __close
    mov esi, [heap_ptr]
    add esi, 8
    mov ecx, edi
    sub ecx, esi
    jmp __file_text
.missing:
    mov eax, @MISSING@
    jmp __trap
.kind:
    mov eax, @READ_KIND@
    jmp __trap
.links:
    mov eax, @READ_LINKS@
    jmp __trap
.failed:
    mov eax, @READ_FAILED@
    jmp __trap
.big:
    mov eax, @TOO_BIG@
    jmp __trap

__fs_write:                      ; esi = path, edi = text -> eax = 1
    cmp dword [edi], @MAX_FILE_BYTES@
    ja __fs_read.big
    push edi
    call __walk
    cmp eax, -1
    je .folder
    call __stat
    test eax, eax
    jnz .new
    call __kind
    cmp eax, 0x8000
    jne .kind
.new:
    mov eax, 295
    mov ebx, [path_fd]
    mov ecx, path_name
    mov edx, 0xA8841             ; O_WRONLY | O_CREAT and the flags of reading
    mov esi, 0600o
    int 0x80
    mov ebx, [path_fd]
    call __close
    test eax, eax
    js .failed
    mov ebx, eax
    call __plain
    jne .links
    mov eax, 93                  ; ftruncate
    xor ecx, ecx
    int 0x80
    pop edi
    mov esi, [edi]
    lea ecx, [edi+8]
.more:
    test esi, esi
    jz .done
    mov edx, esi
    mov eax, 4
    int 0x80
    cmp eax, -4
    je .more
    test eax, eax
    jle .failed
    add ecx, eax
    sub esi, eax
    jmp .more
.done:
    mov eax, 6
    int 0x80
    test eax, eax
    js .failed
    mov eax, 1
    ret
.folder:
    mov eax, @NO_FOLDER@
    jmp __trap
.kind:
    mov eax, @WRITE_KIND@
    jmp __trap
.links:
    mov eax, @WRITE_LINKS@
    jmp __trap
.failed:
    mov eax, @WRITE_FAILED@
    jmp __trap
"""

LIST = r"""
__fs_list:                       ; esi = path ("" or ".": the program's directory) -> eax = the names in it, in order
    mov ecx, [esi]
    test ecx, ecx
    jz .root
    cmp ecx, 1
    jne .inside
    cmp byte [esi+8], '.'
    jne .inside
.root:
    call __open_root
    jmp .open
.inside:
    call __walk
    cmp eax, -1
    je __fs_read.missing
    call __stat
    test eax, eax
    jnz __fs_read.missing
    call __kind
    cmp eax, 0x4000
    jne .kind
    mov eax, 295
    mov ebx, [path_fd]
    mov ecx, path_name
    mov edx, 0xB0000             ; O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC
    int 0x80
    mov ebx, [path_fd]
    call __close
    test eax, eax
    js .failed
.open:
    mov [path_fd], eax
    mov dword [list_count], 0
.block:
    mov eax, 220                 ; getdents64
    mov ebx, [path_fd]
    mov ecx, list_block
    mov edx, 4096
    int 0x80
    test eax, eax
    js .failed
    jz .sort
    mov edi, list_block
    lea esi, [edi+eax]
.entry:                          ; inode 8, offset 8, length 2, kind 1, name
    cmp edi, esi
    jae .block
    movzx ebx, word [edi+16]
    add ebx, edi                 ; the next entry
    push esi
    push ebx
    lea esi, [edi+19]
    cmp byte [esi], '.'
    jne .real
    cmp byte [esi+1], 0
    je .skip
    cmp word [esi+1], '.'        ; `..` and its NUL
    je .skip
.real:
    cmp byte [edi+18], 10        ; a symbolic link
    je .skip
    cmp byte [edi+18], 0         ; a file system that does not say
    jne .add
    push esi
    mov eax, 305
    mov ebx, [path_fd]
    mov ecx, esi
    mov edx, path_link
    mov esi, 1
    int 0x80
    pop esi
    test eax, eax
    jns .skip
.add:
    cmp dword [list_count], @MAX_ITEMS@
    jae .many
    mov edi, esi
    xor eax, eax
    mov ecx, 256
    repne scasb
    lea ecx, [edi-1]
    sub ecx, esi
    call __file_text
    mov ecx, [list_count]
    mov [list_names+ecx*4], eax
    inc dword [list_count]
.skip:
    pop edi
    pop esi
    jmp .entry
.sort:                           ; Shell sort
    mov ebx, [path_fd]
    call __close
    mov eax, [list_count]
.gap:
    shr eax, 1
    jz .sorted
    mov [list_gap], eax
    push eax
.item:
    cmp eax, [list_count]
    jae .smaller
    push eax
    mov ebx, eax
.down:
    mov ecx, ebx
    sub ecx, [list_gap]
    js .placed
    mov esi, [list_names+ecx*4]
    mov edi, [list_names+ebx*4]
    push ecx
    call __tcmp
    pop ecx
    test eax, eax
    jle .placed
    mov esi, [list_names+ecx*4]
    mov edi, [list_names+ebx*4]
    mov [list_names+ecx*4], edi
    mov [list_names+ebx*4], esi
    mov ebx, ecx
    jmp .down
.placed:
    pop eax
    inc eax
    jmp .item
.smaller:
    pop eax
    jmp .gap
.sorted:
    mov eax, [list_count]
    lea eax, [eax*8+8]
    call __new
    mov ecx, [list_count]
    mov [eax], ecx
    xor ebx, ebx
.fill:
    cmp ebx, ecx
    jae .filled
    mov edx, [list_names+ebx*4]
    mov [eax+ebx*8+8], edx
    mov dword [eax+ebx*8+12], 0
    inc ebx
    jmp .fill
.filled:
    ret
.kind:
    mov eax, @NOT_FOLDER@
    jmp __trap
.many:
    mov eax, @LIST_FULL@
    jmp __trap
.failed:
    mov eax, @LIST_FAILED@
    jmp __trap
"""


def runtime(needs, strings, shared, sandbox):
    """(text section lines, data section lines, bss lines) for console input and files. `shared`: the runtime that holds __mem_text."""
    text, data, bss = "", [], []
    at = shared.index("__mem_text:")
    reader = shared[at:shared.index("__chr:", at)]                  # bytes to a text, with its own message for bad UTF-8
    copy = lambda name, message: "\n" + reader.replace("__mem_text:", name + ":").replace("str_ASCII", f"@{message}@")
    if "input" in needs:
        text += INPUT + copy("__input_text", "INPUT_BAD")
        bss += ["align 4", "in_at: resd 1", "in_count: resd 1", "in_skip: resd 1", "in_buffer: resb 4096"]
    if "files" in needs:
        text += FILES + copy("__file_text", "FILE_BAD")
        data += ["sandbox: db " + ", ".join(map(str, sandbox.encode("utf-8") + b"\0"))]
        bss += ["align 4", "path_fd: resd 1", "path_name: resb 256", "path_link: resb 4", "file_stat: resb 128"]
        if "heap" in needs:
            text += LIST
            bss += ["align 4", "list_count: resd 1", "list_gap: resd 1", "list_block: resb 4096", f"list_names: resd {MAX_ITEMS}"]
    text = text.replace("@MAX_FILE_BYTES@", str(MAX_FILE_BYTES)).replace("@MAX_ITEMS@", str(MAX_ITEMS))
    for name, message in MESSAGES.items():
        if f"@{name}@" in text: text = text.replace(f"@{name}@", strings.label(message))
    return text.split("\n"), data, bss
