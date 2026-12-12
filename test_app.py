import pytest
import app
@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(app,"DB",str(tmp_path/"bank.db"))
    monkeypatch.setenv("BANK_API_TOKEN","test-only")
    c=app.app.test_client()
    c.environ_base["HTTP_AUTHORIZATION"]="Bearer test-only"
    return c
def test_transfer(client):
    d=dict(id="T",src="A",dst="B",amount=100)
    assert client.post("/transfers",json=d).status_code==201
    assert client.post("/transfers",json=d).status_code==200
    assert client.get("/accounts/A").json["balance"]==9900
    assert client.get("/accounts/B").json["balance"]==5100
    assert client.post("/transfers",json={**d,"amount":200}).status_code==409
@pytest.mark.parametrize("amount",[0,-1,True,1.5,"10",1000001,None])
def test_invalid(client,amount):
    assert client.post("/transfers",json=dict(id="T",src="A",dst="B",amount=amount)).status_code==400
def test_insufficient(client):
    assert client.post("/transfers",json=dict(id="T",src="A",dst="B",amount=10001)).status_code==409
    assert client.get("/accounts/A").json["balance"]==10000
@pytest.mark.parametrize("id,status",[("A",200),("Z",500)])
def test_soap(client,id,status):
    r=client.post("/soap",data=f'<s:Envelope xmlns:s="{app.NS}" xmlns:b="urn:bank"><s:Body><b:GetBalance><b:id>{id}</b:id></b:GetBalance></s:Body></s:Envelope>')
    assert r.status_code==status
    assert (b"10000" if status==200 else b"Fault") in r.data
def test_malformed(client):
    assert client.post("/soap",data="<bad").status_code==500

@pytest.mark.parametrize("token",["","Bearer wrong","Basic test-only"])
def test_auth(client,token):
    assert client.get("/accounts/A",headers={"Authorization":token}).status_code==401
@pytest.mark.parametrize("payload",["", "<b:id/>", "<b:id>A</b:id><b:id>B</b:id>", "<b:other>A</b:other>", "<b:id>"+("X"*65)+"</b:id>"])
def test_schema(client,payload):
    xml=f'<s:Envelope xmlns:s="{app.NS}" xmlns:b="urn:bank"><s:Body><b:GetBalance>{payload}</b:GetBalance></s:Body></s:Envelope>'
    assert client.post("/soap",data=xml).status_code==500
@pytest.mark.parametrize("src,dst",[("A","A"),("Z","B"),("A","Z"),("","B")])
def test_accounts(client,src,dst):
    assert client.post("/transfers",json=dict(id="T",src=src,dst=dst,amount=1)).status_code in (400,404)
    assert client.get("/accounts/A").json["balance"]==10000
