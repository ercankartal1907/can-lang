import sys
print('msgid ""\nmsgstr ""\n"Language: tr\\n"\n"MIME-Version: 1.0\\n"\n"Content-Type: text/plain; charset=UTF-8\\n"\n"Content-Transfer-Encoding: 8bit\\n"\n"Plural-Forms: nplurals=2; plural=(n != 1);\\n"\n')
for s in sys.stdin.read().splitlines():
    if "|" not in s: continue
    a,c=s.split("|",1)
    print(("#, c-format\n" if "%" in a else "")+f'msgid "{a}"\nmsgstr "{c}"\n')
if len(sys.argv)>1: print(sys.argv[1])
