import struct as s
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
u16=lambda o:s.unpack_from('<H',b,o)[0];u32=lambda o:s.unpack_from('<I',b,o)[0]
pe=u32(60);opt=pe+24; sect=opt+u16(pe+20); sections=[(u32(o+12),u32(o+16),u32(o+20)) for o in range(sect,sect+40*u16(pe+6),40)]
def rva(r):
 for a,n,o in sections:
  if a<=r<a+n:return o+r-a
 raise ValueError(hex(r))
cli=rva(u32(opt+96+14*8));md=rva(u32(cli+8)); p=md+16+u32(md+12); n=u16(p+2);p+=4; streams={}
for i in range(n):
 o,l=u32(p),u32(p+4); e=b.index(0,p+8);name=b[p+8:e].decode();streams[name]=(md+o,l);p=(e+4)//4*4
print(streams)
so,sl=streams['#Strings'];us,ul=streams['#US'];t,_=streams['#~'];hs=b[t+6];valid=s.unpack_from('<Q',b,t+8)[0];p=t+24; rows={}
for i in range(64):
 if valid>>i&1:rows[i]=u32(p);p+=4
print(rows,hs)
S=4 if hs&1 else 2;G=4 if hs&2 else 2;B=4 if hs&4 else 2
I=lambda t:4 if rows.get(t,0)>=65536 else 2
C=lambda bits,*ts:4 if max([rows.get(t,0) for t in ts])>=1<<(16-bits) else 2
schema={0:[2,S,G,G,G],1:[C(2,0,26,35,1),S,S],2:[4,S,S,C(2,2,1,27),I(4),I(6)],3:[I(4)],4:[2,S,B],5:[I(6)],6:[4,2,2,S,B,I(8)],7:[I(8)],8:[2,2,S],9:[I(2),C(2,2,1,27)],10:[C(3,2,1,26,6,27),S,B],11:[2,C(2,4,8,23),B],12:[C(5,6,4,1,2,8,9,10,0,14,23,20,17,26,27,32,35,38,39,40,42,44,43),C(3,6,10),B],13:[C(1,4,8),B],14:[2,C(2,2,6,32),B],15:[2,4,I(2)],16:[4,I(4)],17:[B],18:[I(2),I(20)],19:[I(20)],20:[2,S,C(2,2,1,27)],21:[I(2),I(23)],22:[I(23)],23:[2,S,B],24:[2,I(6),C(1,20,23)],25:[I(2),C(1,6,10),C(1,6,10)],26:[S],27:[B],28:[2,C(1,4,6),S,I(26)],29:[4,I(4)]}
tables={}
for i,n in rows.items():
 if i not in schema:break
 lens=schema[i];size=sum(lens); rr=[]
 for j in range(n):
  vals=[];q=p+j*size
  for z in lens:vals.append(int.from_bytes(b[q:q+z],'little'));q+=z
  rr.append(vals)
 tables[i]=rr;p+=n*size
strg=lambda n:b[so+n:b.index(0,so+n)].decode(errors='replace')
def userstr(n):
 p=us+n; a=b[p];p+=1
 if a&0x80:
  if a&0x40:a=((a&0x1f)<<24)|int.from_bytes(b[p:p+3],'big');p+=3
  else:a=((a&0x3f)<<8)|b[p];p+=1
 return b[p:p+a-1].decode('utf-16le',errors='replace')
def il(i):
 a=tables[6][i-1][0];p=rva(a); h=b[p]
 if h&3==2:return b[p+1:p+1+(h>>2)]
 n=u32(p+4);start=p+(u16(p)>>12)*4;return b[start:start+n]
def name(i,t=6):
 x=tables[t][i-1];return strg(x[{6:3,4:1,10:1,2:1}[t]])
if __name__=='__main__':
 for i,x in enumerate(tables[4],1):
  n=name(i,4)
  if 'DECRYPT' in n or 'KEY' in n:print('field',hex(i),n)
 for i,x in enumerate(tables[6],1):
  n=name(i)
  if any(k in n.lower() for k in ['decrypt','encrypt','standardpoint','restore','calstate','sendcmd','linear','initstandard']):
   print('method',hex(i),n,il(i).hex(' ')[:1600]);
   data=il(i)
   for j,c in enumerate(data[:-4]):
    if c==0x72 and data[j+4]==0x70:
     try:print('  US',j,repr(userstr(int.from_bytes(data[j+1:j+4],'little'))))
     except:pass
