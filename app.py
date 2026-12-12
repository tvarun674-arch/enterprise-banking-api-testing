from flask import Flask, request, jsonify, Response
import sqlite3, os, xml.etree.ElementTree as ET
from lxml import etree
from pathlib import Path
import hmac
app=Flask(__name__)
app.config["MAX_CONTENT_LENGTH"]=65536
SCHEMA=etree.XMLSchema(etree.parse(str(Path(__file__).with_name("bank.xsd"))))
@app.before_request
def authenticate():
    if request.path in ("/health","/bank.wsdl","/demo/accounts/A","/demo/accounts/B"): return
    expected=os.getenv("BANK_API_TOKEN","")
    supplied=request.headers.get("Authorization","")
    if not expected or not hmac.compare_digest(supplied.encode(),("Bearer "+expected).encode()):
        return {"error":"unauthorized"},401

DB=os.getenv("BANK_DB","bank.db")
def connect():
    c=sqlite3.connect(DB, timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY,balance INTEGER CHECK(balance>=0))")
    c.execute("CREATE TABLE IF NOT EXISTS transfers(id TEXT PRIMARY KEY,src TEXT,dst TEXT,amount INTEGER)")
    c.executemany("INSERT OR IGNORE INTO accounts VALUES(?,?)",[("A",10000),("B",5000)])
    c.commit()
    return c
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/demo/accounts/<id>")
def demo_account(id):
    if id not in ("A","B"): return {"error":"not found"},404
    return account(id)

@app.after_request
def demo_cors(response):
    if request.path.startswith("/demo/"):
        response.headers["Access-Control-Allow-Origin"]="https://varun-virtusa-qa-portfolio.vercel.app"
        response.headers["Vary"]="Origin"
        response.headers["Cache-Control"]="no-store"
    return response

@app.get("/accounts/<id>")
def account(id):
    with connect() as c: row=c.execute("SELECT balance FROM accounts WHERE id=?",(id,)).fetchone()
    return ({"id":id,"balance":row[0]} if row else ({"error":"not found"},404))
@app.post("/transfers")
def transfer():
    d=request.get_json(silent=True)
    if not isinstance(d,dict): return {"error":"invalid body"},400
    key,src,dst,amount=[d.get(k) for k in ("id","src","dst","amount")]
    if not all(isinstance(x,str) and x for x in (key,src,dst)) or src==dst or type(amount)!=int or not 0<amount<=1000000: return {"error":"invalid transfer"},400
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT src,dst,amount FROM transfers WHERE id=?",(key,)).fetchone()
        if old: return ({"id":key,"status":"completed"},200) if old==(src,dst,amount) else ({"error":"id conflict"},409)
        rows=dict(c.execute("SELECT id,balance FROM accounts WHERE id IN (?,?)",(src,dst)))
        if len(rows)!=2: return {"error":"not found"},404
        if rows[src]<amount: return {"error":"insufficient funds"},409
        c.execute("UPDATE accounts SET balance=balance-? WHERE id=?",(amount,src))
        c.execute("UPDATE accounts SET balance=balance+? WHERE id=?",(amount,dst))
        c.execute("INSERT INTO transfers VALUES(?,?,?,?)",(key,src,dst,amount))
    return {"id":key,"status":"completed"},201
NS="http://schemas.xmlsoap.org/soap/envelope/"
BANK="urn:bank"
def envelope(tag,value,status=200):
    e=ET.Element("{"+NS+"}Envelope"); b=ET.SubElement(e,"{"+NS+"}Body")
    if status!=200:
        f=ET.SubElement(b,"{"+NS+"}Fault"); ET.SubElement(f,"faultcode").text="Client"; ET.SubElement(f,"faultstring").text=value
    else:
        r=ET.SubElement(b,"{"+BANK+"}"+tag); ET.SubElement(r,"{"+BANK+"}balance").text=str(value)
    return Response(ET.tostring(e),status=status,mimetype="text/xml")
@app.get("/bank.wsdl")
def wsdl(): return Response(open("bank.wsdl").read(),mimetype="text/xml")
@app.post("/soap")
def soap():
    try:
        root=etree.fromstring(request.data,parser=etree.XMLParser(resolve_entities=False,no_network=True))
        if root.getroottree().docinfo.doctype: raise ValueError()
        body=root.find("{"+NS+"}Body")
        if body is None or len(body)!=1 or not SCHEMA.validate(body[0]): raise ValueError()
        if root.tag!="{"+NS+"}Envelope": raise ValueError()
        op=root.find("./{"+NS+"}Body/{"+BANK+"}GetBalance/{"+BANK+"}id")
        if op is None or not op.text: raise ValueError()
    except (etree.XMLSyntaxError,ValueError): return envelope("","Invalid SOAP request",500)
    with connect() as c: row=c.execute("SELECT balance FROM accounts WHERE id=?",(op.text,)).fetchone()
    return envelope("GetBalanceResponse",row[0]) if row else envelope("","Account not found",500)
if __name__=="__main__": app.run(host="0.0.0.0",port=8000)
