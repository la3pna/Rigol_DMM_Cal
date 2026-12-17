from pathlib import Path
import struct as s, collections
U16=lambda b,o=0:s.unpack_from('<H',b,o)[0];U32=lambda b,o=0:s.unpack_from('<I',b,o)[0]
def workbook(p):
 b=Path(p).read_bytes();ss=1<<U16(b,30);sect=lambda i:b[(i+1)*ss:(i+2)*ss]; fatids=[x for x in s.unpack_from('<109I',b,76) if x<0xfffffffa]; nxt=U32(b,68)
 for _ in range(U32(b,72)):
  d=sect(nxt); vals=s.unpack('<'+'I'*(ss//4),d);fatids.extend(x for x in vals[:-1] if x<0xfffffffa);nxt=vals[-1]
 fat=sum([list(s.unpack('<'+'I'*(ss//4),sect(x))) for x in fatids],[])
 def chain(i):
  seen=set();r=[]
  while i<0xfffffffa and i not in seen:seen.add(i);r.append(sect(i));i=fat[i]
  return b''.join(r)
 directory=chain(U32(b,48));
 for i in range(0,len(directory),128):
  d=directory[i:i+128];n=U16(d,64)
  if n and d[:n-2].decode('utf-16le') in ('Workbook','Book'):return chain(U32(d,116))[:U32(d,120)]
 raise ValueError('workbook not found')
def records(b,start=0):
 p=start
 while p+4<=len(b):
  t,l=s.unpack_from('<HH',b,p);p+=4;d=b[p:p+l];p+=l;yield t,d
  if t==0x0a:break
class SST:
 def __init__(self,chunks):self.chunks=chunks;self.i=0;self.o=8
 def rem(self):return len(self.chunks[self.i])-self.o
 def next(self):self.i+=1;self.o=0
 def read(self,n):
  out=b''
  while n:
   if not self.rem():self.next()
   k=min(self.rem(),n);out+=self.chunks[self.i][self.o:self.o+k];self.o+=k;n-=k
  return out
 def string(self):
  n=U16(self.read(2));flag=self.read(1)[0];rich=U16(self.read(2)) if flag&8 else 0;ext=U32(self.read(4)) if flag&4 else 0;wide=flag&1;parts=[]
  while n:
   if not self.rem():self.next();wide=self.read(1)[0]&1
   k=min(n,self.rem()//(1+wide));assert k>0
   parts.append(self.read(k*(1+wide)).decode('utf-16le' if wide else 'latin1'));n-=k
  self.read(rich*4+ext);return ''.join(parts)
def rk(v):
 if v&2:r=s.unpack('<i',s.pack('<I',v))[0]>>2
 else:r=s.unpack('<d',s.pack('<II',0,v&0xfffffffc))[0]
 return r/100 if v&1 else r
def sheets(p):
 b=workbook(p);rr=list(records(b));bounds=[];ss=[]
 for i,(t,d) in enumerate(rr):
  if t==0x85:bounds.append((U32(d),d[8:8+d[6]*(1+(d[7]&1))].decode('utf-16le' if d[7]&1 else 'latin1')))
  if t==0xfc:
   chunks=[d];j=i+1
   while j<len(rr) and rr[j][0]==0x3c:chunks.append(rr[j][1]);j+=1
   r=SST(chunks);ss=[r.string() for _ in range(U32(d,4))]
 for off,name in bounds:
  rows=collections.defaultdict(dict)
  for t,d in records(b,off):
   if t==0xfd:r,c,xf,idx=s.unpack('<HHHI',d);rows[r][c]=ss[idx]
   elif t==0x203:r,c,xf,v=s.unpack('<HHHd',d);rows[r][c]=v
   elif t==0x27e:r,c,xf,v=s.unpack('<HHHI',d);rows[r][c]=rk(v)
   elif t==0xbd:
    r,c=s.unpack_from('<HH',d)
    for o in range(4,len(d)-2,6):rows[r][c]=rk(U32(d,o+2));c+=1
   elif t==0x06 and len(d)>=14:
    r,c,xf=s.unpack_from('<HHH',d);v=d[6:14]
    if v[-2:]!=b'\xff\xff':rows[r][c]=s.unpack('<d',v)[0]
   elif t==0x205:r,c,xf,v,e=s.unpack('<HHHBB',d);rows[r][c]=v if not e else None
  yield name,rows
if __name__=='__main__':
 import sys
 for p in sys.argv[1:]:
  print('FILE',p)
  for n,rows in sheets(p):
   print('SHEET',n,len(rows))
   for r,cs in list(rows.items())[:25]:print(r+1,cs)
