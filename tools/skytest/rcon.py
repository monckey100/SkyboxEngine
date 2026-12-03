import socket,struct,sys
def run(*cmds,port=25598,pw='skytest'):
    s=socket.create_connection(('127.0.0.1',port),20); out=[]
    def rd():
        b=b''
        while len(b)<4: b+=s.recv(4-len(b))
        n=struct.unpack('<i',b)[0]; b=b''
        while len(b)<n: b+=s.recv(n-len(b))
        return b[8:-2].decode('utf-8','replace')
    def tx(t,p): b=struct.pack('<ii',1,t)+p.encode()+b'\0\0'; s.sendall(struct.pack('<i',len(b))+b)
    tx(3,pw); rd()
    for c in cmds: tx(2,c); out.append(rd())
    return out
if __name__=='__main__':
    for c,o in zip(sys.argv[1:],run(*sys.argv[1:])): print('>',c,'\n ',o)
