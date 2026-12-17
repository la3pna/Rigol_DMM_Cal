"""Static CIL listing for this PE/CLR package; fail closed on unknown opcodes.
Usage: python disassemble_il.py SnipeCalVER.exe [method id in hex or name ...]
No execution or instrument communication.
"""
import struct, sys
import inspect_dotnet as m
ops={}
def group(start, names, kind=''):
    for i,n in enumerate(names.split()):
        if n!='_': ops[start+i]=(n,kind)
group(0x00,'nop break ldarg.0 ldarg.1 ldarg.2 ldarg.3 ldloc.0 ldloc.1 ldloc.2 ldloc.3 stloc.0 stloc.1 stloc.2 stloc.3')
group(0x0e,'ldarg.s ldarga.s starg.s ldloc.s ldloca.s stloc.s','u1')
group(0x14,'ldnull ldc.i4.m1 ldc.i4.0 ldc.i4.1 ldc.i4.2 ldc.i4.3 ldc.i4.4 ldc.i4.5 ldc.i4.6 ldc.i4.7 ldc.i4.8')
for op,n,k in [(0x1f,'ldc.i4.s','i1'),(0x20,'ldc.i4','i4'),(0x21,'ldc.i8','i8'),(0x22,'ldc.r4','f4'),(0x23,'ldc.r8','f8'),(0x27,'jmp','tok'),(0x28,'call','tok'),(0x29,'calli','tok'),(0x45,'switch','switch')]:ops[op]=(n,k)
group(0x25,'dup pop');group(0x2a,'ret')
bs='br brfalse brtrue beq bge bgt ble blt bne.un bge.un bgt.un ble.un blt.un'
group(0x2b,' '.join(x+'.s' for x in bs.split()),'b1');group(0x38,bs,'b4')
group(0x46,'ldind.i1 ldind.u1 ldind.i2 ldind.u2 ldind.i4 ldind.u4 ldind.i8 ldind.i ldind.r4 ldind.r8 ldind.ref stind.ref stind.i1 stind.i2 stind.i4 stind.i8 stind.r4 stind.r8 add sub mul div div.un rem rem.un and or xor shl shr shr.un neg not conv.i1 conv.i2 conv.i4 conv.i8 conv.r4 conv.r8 conv.u4 conv.u8')
group(0x6f,'callvirt cpobj ldobj ldstr newobj castclass isinst','tok');group(0x76,'conv.r.un');group(0x79,'unbox','tok');group(0x7a,'throw');group(0x7b,'ldfld ldflda stfld ldsfld ldsflda stsfld stobj','tok')
group(0x82,'conv.ovf.i1.un conv.ovf.i2.un conv.ovf.i4.un conv.ovf.i8.un conv.ovf.u1.un conv.ovf.u2.un conv.ovf.u4.un conv.ovf.u8.un conv.ovf.i.un conv.ovf.u.un');group(0x8c,'box newarr','tok');group(0x8e,'ldlen');group(0x8f,'ldelema','tok');group(0x90,'ldelem.i1 ldelem.u1 ldelem.i2 ldelem.u2 ldelem.i4 ldelem.u4 ldelem.i8 ldelem.i ldelem.r4 ldelem.r8 ldelem.ref stelem.i stelem.i1 stelem.i2 stelem.i4 stelem.i8 stelem.r4 stelem.r8 stelem.ref');group(0xa3,'ldelem stelem unbox.any','tok')
group(0xb3,'conv.ovf.i1 conv.ovf.u1 conv.ovf.i2 conv.ovf.u2 conv.ovf.i4 conv.ovf.u4 conv.ovf.i8 conv.ovf.u8');group(0xc2,'refanyval','tok');group(0xc3,'ckfinite');group(0xc6,'mkrefany','tok');group(0xd0,'ldtoken','tok');group(0xd1,'conv.u2 conv.u1 conv.i conv.ovf.i conv.ovf.u add.ovf add.ovf.un mul.ovf mul.ovf.un sub.ovf sub.ovf.un endfinally');group(0xdd,'leave','b4');group(0xde,'leave.s','b1');group(0xdf,'stind.i conv.u');group(0xfe00,'arglist ceq cgt cgt.un clt clt.un');group(0xfe06,'ldftn ldvirtftn','tok');group(0xfe09,'ldarg ldarga starg ldloc ldloca stloc','u2');group(0xfe0f,'localloc');group(0xfe11,'endfilter');group(0xfe12,'unaligned.','u1');group(0xfe13,'volatile. tail.');group(0xfe15,'initobj constrained.','tok');group(0xfe17,'cpblk initblk');group(0xfe1a,'rethrow');group(0xfe1c,'sizeof','tok');group(0xfe1d,'refanytype readonly.')
owner={}
for j,t in enumerate(m.tables[2]):
    end=m.tables[2][j+1][5] if j+1<len(m.tables[2]) else len(m.tables[6])+1
    for i in range(t[5],end):owner[i]=m.strg(t[1])
def token(v):
    t,i=v>>24,v&0xffffff
    try:
        if t==0x70:return repr(m.userstr(i))
        if t==6:return owner.get(i,'?')+'::'+m.name(i)
        if t in (4,10,2):return m.name(i,t)
        if t==1:return m.strg(m.tables[1][i-1][1])
    except (IndexError,ValueError):pass
    return ''
def decode(data):
    p=0
    while p<len(data):
        a=p;op=data[p];p+=1
        if op==0xfe:op=op*256+data[p];p+=1
        if op not in ops:raise ValueError(f'unknown opcode {op:x} at {a:x}')
        n,k=ops[op];v=''
        if k=='switch':
            count=struct.unpack_from('<I',data,p)[0];p+=4
            offsets=struct.unpack_from('<'+'i'*count,data,p);p+=count*4;v=','.join(f'IL_{p+x:04x}' for x in offsets)
        elif k:
            fmt={'u1':'B','u2':'H','i1':'b','i4':'i','i8':'q','f4':'f','f8':'d','b1':'b','b4':'i','tok':'I'}[k];x=struct.unpack_from('<'+fmt,data,p)[0];p+=struct.calcsize('<'+fmt)
            v=f'IL_{p+x:04x}' if k.startswith('b') else (f'0x{x:08x} {token(x)}' if k=='tok' else str(x))
        yield a,n,v
if __name__=='__main__':
    targets=sys.argv[2:]
    for i,row in enumerate(m.tables[6],1):
        if not row[0]:continue
        if targets and not any(x in (m.name(i),hex(i)) for x in targets):continue
        print(f'\nMETHOD 0x0600{i:04x} {owner.get(i)}::{m.name(i)} RVA={row[0]:x}')
        try:
            for a,n,v in decode(m.il(i)):print(f'IL_{a:04x}: {n:16} {v}')
        except (ValueError,struct.error) as e:print('ERROR',e)
