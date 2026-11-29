# Transcribes RFC 7541 Appendix C.2-C.6 for vectors.hirsel. Usage: vectors.py rfc7541.txt
import re,sys
lines=open(sys.argv[1]).read().split("\n")
# drop page furniture
clean=[l for l in lines if not re.match(r'^(Peon & Ruellan|RFC 7541 )',l) and '\f' not in l]
text='\n'.join(clean)
secs=re.split(r'^(C\.[2-6]\.\d)\.  .*$',text,flags=re.M)
out={}
for k in range(1,len(secs),2):
    name=secs[k]; body=secs[k+1]
    hl=body.split('Header list to encode:')[1].split('Hex dump of encoded data:')[0]
    fields=[]
    for l in hl.strip().split('\n'):
        l=l.strip()
        if not l: continue
        j=l.index(': ',1); fields.append((l[:j],l[j+2:]))
    hx=body.split('Hex dump of encoded data:')[1].split('Decoding process:')[0]
    data=''
    for l in hx.strip().split('\n'):
        if '|' not in l: continue
        data+=l.split('|')[0].replace(' ','')
    tb=re.split(r'Dynamic [Tt]able \(after decoding\):',body)[1].split('Decoded header list:')[0]
    table=[];size=0
    if 'empty' not in tb.split('\n')[0]:
        cur=None
        for l in tb.split('\n'):
            m=re.match(r'\s*\[\s*(\d+)\] \(s =\s*(\d+)\) (.*)$',l)
            if m:
                cur=[int(m.group(2)),m.group(3)]; table.append(cur); continue
            m=re.match(r'\s*Table size:\s*(\d+)',l)
            if m: size=int(m.group(1)); cur=None; continue
            if cur is not None and l.strip(): cur[1]+=' '+l.strip()
        t2=[]
        for s,e in table:
            j=e.index(': ',1); n,v=e[:j],e[j+2:]
            assert len(n)+len(v)+32==s,(name,e,s)
            t2.append((n,v))
        table=t2
        assert sum(len(n)+len(v)+32 for n,v in table)==size,(name,size)
    out[name]=(fields,bytes.fromhex(data),table,size)
def hb(b): return 'b"'+''.join('\\x%02x'%c for c in b)+'"'
def hs(s): return 'b"'+s.replace('"','\\x22')+'"'
def pairs(ps):
    return hs(''.join('%s: %s\\n'%(n,v) for n,v in ps))
print('// RFC 7541 Appendix C.2-C.6, transcribed mechanically from the RFC text by')
print('// tools/vectors.py from the RFC (hex dumps, header lists, tables and sizes).')
print('// Each table entry was checked against its printed size when transcribed.')
print()
for name,(f,d,t,s) in out.items():
    fn=name.replace('.','_').lower()
    print('fn %s() -> Vector {'%fn)
    print('    Vector(block: %s,'%hb(d))
    print('        fields: %s,'%pairs(f))
    print('        table: %s, size: %d)'%(pairs(t),s))
    print('}')
    print()
