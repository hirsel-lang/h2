import re,sys
t=open(sys.argv[1]).read()  # usage: static.py rfc7541.txt > hpack_tables.hirsel
a=t.index('Appendix A.  Static Table Definition')
a=t.index('| 1     |',a)
rows=re.findall(r'^\s*\| (\d+)\s+\| (\S+)\s+\|([^|]*)\|',t[a:a+9000],re.M)
ents=[]
for i,n,v in rows:
    ents.append((int(i),n,v.strip()))
assert [e[0] for e in ents]==list(range(1,62)),ents
text='';offs=[]
for i,n,v in ents:
    na=len(text);text+=n;va=len(text);text+=v
    offs.append((na,len(n),va,len(v)))
print('// RFC 7541 Appendix A, transcribed mechanically: 61 (name, value) entries.')
print('const STATIC_TEXT: String = "%s"'%text)
print()
print('/// (name start, name length, value start, value length) in STATIC_TEXT, by index - 1.')
s='const STATIC_ENTRIES: Inline[(u16, u8, u16, u8), 61] = ['+', '.join('(%d, %d, %d, %d)'%o for o in offs)+']'
print(s)
