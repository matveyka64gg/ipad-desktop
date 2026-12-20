import secrets, hashlib, ipaddress, time
from datetime import datetime,timezone,timedelta
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
from win32crypt import CryptProtectData,CryptUnprotectData
from control import DATA,C,json

cert=DATA/'panel.pem'
key=DATA/'private.pem'
protected=DATA/'dpapi.bin'
ticket=DATA/'pair.bin'
url=f"https://{C['ip']}:{C['port']}"

def secure(data):
    return CryptProtectData(data,'iPadDesktop',None,None,None,0)
def plain(path):
    return CryptUnprotectData(path.read_bytes(),None,None,None,0)[1]

def tls():
    ip=ipaddress.ip_address(C['ip'])
    device=ipaddress.ip_address(C['ipad'])
    if not any(ip in ipaddress.ip_network(x) for x in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')) or ip not in ipaddress.ip_network(C['network']) or device not in ipaddress.ip_network(C['network']) or device==ip:
        raise ValueError('Проверьте адреса LAN')
    now=datetime.now(timezone.utc)
    if cert.exists() and key.exists() and protected.exists():
        old=x509.load_pem_x509_certificate(cert.read_bytes())
        if old.not_valid_after_utc>now+timedelta(days=1) and ip in old.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress):
            return plain(protected).decode()
    pwd=secrets.token_hex(32).encode()
    k=ec.generate_private_key(ec.SECP256R1())
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'ipad desktop')])
    c=(x509.CertificateBuilder().issuer_name(name).subject_name(name).public_key(k.public_key())
       .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5))
       .not_valid_after(now+timedelta(days=180)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]),False)
       .add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
       .add_extension(x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]),False).sign(k,hashes.SHA256()))
    protected.write_bytes(secure(pwd))
    key.write_bytes(k.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.BestAvailableEncryption(pwd)))
    cert.write_bytes(c.public_bytes(ser.Encoding.PEM))
    return pwd.decode()

def issue():
    pin=f'{secrets.randbelow(10**8):08d}'
    tmp=ticket.with_suffix('.new')
    tmp.write_bytes(secure(json.dumps([pin,time.time()+180]).encode()))
    tmp.replace(ticket)
    return pin

if __name__=='__main__':
    import tkinter as tk
    tls()
    fp=x509.load_pem_x509_certificate(cert.read_bytes()).fingerprint(hashes.SHA256()).hex(':').upper()
    root=tk.Tk()
    root.title('ipad desktop  /  Подключение')
    root.configure(bg='#101727',padx=32,pady=24)
    for s,n,color in [(url,20,'white'),('Одноразовый код для браузера  ·  3 минуты',12,'#a6bbd6'),(issue(),36,'#73efda'),('SHA-256  ·  Сверьте сертификат перед входом',11,'white'),(fp[:47]+'\n'+fp[48:],11,'#a6bbd6')]:
        tk.Label(root,text=s,font=('Consolas',n),fg=color,bg='#101727',pady=6).pack()
    root.after(180000,root.destroy)
    root.mainloop()

