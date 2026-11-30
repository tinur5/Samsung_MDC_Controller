"""Einfaches Test-Display: lauscht auf 127.0.0.1:1515 und bestätigt MDC-Befehle (nur zum Ausprobieren des Tools)."""
import socket
srv=socket.socket();srv.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);srv.bind(("127.0.0.1",1515));srv.listen(5)
def ack(cmd,did,vals):
    body=[0xFF,did,len(vals)+2,ord('A'),cmd]+vals
    return bytes([0xAA]+body+[sum(body)&0xFF])
while True:
    c,_=srv.accept();d=c.recv(64);print("GOT",d.hex(" "),flush=True)
    assert sum(d[1:-1])&0xFF==d[-1]
    cmd,did=d[1],d[2]
    if cmd==0x00:c.sendall(ack(0,did,[1,20,0,0x23,0,0,0]))
    elif d[2]!=0xFE:c.sendall(ack(cmd,did,list(d[4:-1])))
    c.close()
