import pytest
import app
from test_app import client

@pytest.mark.parametrize("amount",[1,2,99,100,101,4999,5000,5001,9998,9999,10000])
@pytest.mark.parametrize("src,dst,initial,other",[("A","B",10000,5000),("B","A",5000,10000)])
def test_transfer_boundaries(client,amount,src,dst,initial,other):
    r=client.post("/transfers",json=dict(id="T",src=src,dst=dst,amount=amount))
    assert r.status_code==(201 if amount<=initial else 409)
    moved=amount if amount<=initial else 0
    assert client.get("/accounts/"+src).json["balance"]==initial-moved
    assert client.get("/accounts/"+dst).json["balance"]==other+moved

@pytest.mark.parametrize("field",["id","src","dst","amount"])
@pytest.mark.parametrize("value",[None,[],{},False,""])
def test_invalid_field_types(client,field,value):
    d=dict(id="T",src="A",dst="B",amount=1)
    d[field]=value
    assert client.post("/transfers",json=d).status_code==400
    assert client.get("/accounts/A").json["balance"]==10000

@pytest.mark.parametrize("method,path",[("GET","/accounts/A"),("GET","/accounts/B"),("POST","/transfers"),("POST","/soap")])
@pytest.mark.parametrize("auth",["","Bearer wrong","bearer test-only","Bearer test-only extra"])
def test_protected_routes(client,method,path,auth):
    assert client.open(path,method=method,headers={"Authorization":auth}).status_code==401

@pytest.mark.parametrize("payload",["<b:id>Z</b:id>","<b:id> </b:id>","<id>A</id>","<b:id>A</b:id><b:extra/>","<b:id><b:x/></b:id>","<b:id xmlns:b='urn:wrong'>A</b:id>","<b:id>"+("A"*64)+"</b:id>","<b:id>"+("A"*66)+"</b:id>"])
def test_soap_fault_variants(client,payload):
    xml=f'<s:Envelope xmlns:s="{app.NS}" xmlns:b="urn:bank"><s:Body><b:GetBalance>{payload}</b:GetBalance></s:Body></s:Envelope>'
    r=client.post("/soap",data=xml)
    assert r.status_code==500
    assert b"Fault" in r.data

@pytest.mark.parametrize("amount",[1,100,4999,5000,9999,10000])
def test_replay_conserves_money(client,amount):
    d=dict(id="replay",src="A",dst="B",amount=amount)
    assert client.post("/transfers",json=d).status_code==201
    for _ in range(3):
        assert client.post("/transfers",json=d).status_code==200
    assert client.get("/accounts/A").json["balance"]==10000-amount
    assert client.get("/accounts/B").json["balance"]==5000+amount

@pytest.mark.parametrize("body",["null","[]","true","42","{broken","\"text\""])
def test_non_object_json(client,body):
    assert client.post("/transfers",data=body,content_type="application/json").status_code==400

def test_doctype_rejected(client):
    xml=f'<!DOCTYPE x [<!ENTITY y "A">]><s:Envelope xmlns:s="{app.NS}" xmlns:b="urn:bank"><s:Body><b:GetBalance><b:id>&y;</b:id></b:GetBalance></s:Body></s:Envelope>'
    assert client.post("/soap",data=xml).status_code==500

def test_soap_after_transfer(client):
    assert client.post("/transfers",json=dict(id="T",src="A",dst="B",amount=123)).status_code==201
    xml=f'<s:Envelope xmlns:s="{app.NS}" xmlns:b="urn:bank"><s:Body><b:GetBalance><b:id>A</b:id></b:GetBalance></s:Body></s:Envelope>'
    assert b"9877" in client.post("/soap",data=xml).data
