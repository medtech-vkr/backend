from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from uuid import UUID, uuid4
from secrets import token_urlsafe
from hashlib import sha256
import boto3
from botocore.client import Config as BotoConfig
from cryptography.fernet import Fernet
from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from app.config import settings

engine=create_engine(settings.database_url,pool_pre_ping=True); SessionLocal=sessionmaker(bind=engine)
pwd=PasswordHash.recommended(); bearer=HTTPBearer(auto_error=False)
class Base(DeclarativeBase): pass
class User(Base):
 __tablename__="users"; id:Mapped[UUID]=mapped_column(primary_key=True,default=uuid4); login:Mapped[str]=mapped_column(String(255),unique=True,index=True); password_hash:Mapped[str]=mapped_column(String(255)); first_name_enc:Mapped[str]=mapped_column(String(1024)); last_name_enc:Mapped[str]=mapped_column(String(1024)); patronymic_enc:Mapped[str|None]=mapped_column(String(1024),nullable=True); workplace_enc:Mapped[str|None]=mapped_column(String(1024),nullable=True); role:Mapped[str]=mapped_column(String(100),default="user"); is_active:Mapped[bool]=mapped_column(Boolean,default=True); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); last_login_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
class RefreshSession(Base):
 __tablename__="refresh_sessions"; id:Mapped[UUID]=mapped_column(primary_key=True,default=uuid4); user_id:Mapped[UUID]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"),index=True); token_hash:Mapped[str]=mapped_column(String(64),unique=True,index=True); expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True)); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); revoked_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
class Upload(Base):
 __tablename__="uploads"; id:Mapped[UUID]=mapped_column(primary_key=True,default=uuid4); user_id:Mapped[UUID]=mapped_column(ForeignKey("users.id"),index=True); folder_name:Mapped[str]=mapped_column(String(255)); status:Mapped[str]=mapped_column(String(30),default="pending"); expected_file_count:Mapped[int]=mapped_column(Integer); expected_bytes:Mapped[int]=mapped_column(BigInteger); uploaded_file_count:Mapped[int]=mapped_column(Integer,default=0); uploaded_bytes:Mapped[int]=mapped_column(BigInteger,default=0); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); last_activity_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); completed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True); cleanup_retry_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True); last_error_code:Mapped[str|None]=mapped_column(String(100),nullable=True)
class UploadFile(Base):
 __tablename__="upload_files"; id:Mapped[UUID]=mapped_column(primary_key=True,default=uuid4); upload_id:Mapped[UUID]=mapped_column(ForeignKey("uploads.id",ondelete="CASCADE"),index=True); relative_path:Mapped[str]=mapped_column(String(1024)); size_bytes:Mapped[int]=mapped_column(BigInteger); actual_size_bytes:Mapped[int|None]=mapped_column(BigInteger,nullable=True); object_key:Mapped[str]=mapped_column(String(1200),unique=True); status:Mapped[str]=mapped_column(String(30),default="pending"); etag:Mapped[str|None]=mapped_column(String(255),nullable=True); uploaded_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True); verified_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
class UploadEvent(Base):
 __tablename__="upload_events"; id:Mapped[UUID]=mapped_column(primary_key=True,default=uuid4); upload_id:Mapped[UUID]=mapped_column(ForeignKey("uploads.id",ondelete="CASCADE"),index=True); file_id:Mapped[UUID|None]=mapped_column(ForeignKey("upload_files.id",ondelete="SET NULL"),nullable=True); event_type:Mapped[str]=mapped_column(String(100)); payload_json:Mapped[str|None]=mapped_column(String(4000),nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
def db():
 with SessionLocal() as s: yield s
def fernet():
 if not settings.encryption_key: raise RuntimeError("ENCRYPTION_KEY is required")
 return Fernet(settings.encryption_key.encode())
def enc(v): return fernet().encrypt(v.encode()).decode()
def dec(v): return fernet().decrypt(v.encode()).decode()
def token_hash(token: str) -> str: return sha256(token.encode()).hexdigest()
def new_access_token(user_id: UUID) -> str:
 return jwt.encode({"sub":str(user_id),"exp":datetime.now(timezone.utc)+timedelta(minutes=settings.jwt_ttl_minutes)},settings.jwt_secret,algorithm="HS256")
def issue_refresh(u, s):
 raw=token_urlsafe(64); s.add(RefreshSession(user_id=u.id,token_hash=token_hash(raw),expires_at=datetime.now(timezone.utc)+timedelta(days=30))); s.commit(); return raw
def user(creds:HTTPAuthorizationCredentials=Depends(bearer),s:Session=Depends(db)):
 if not creds: raise HTTPException(401,"Authorization required")
 try: p=jwt.decode(creds.credentials,settings.jwt_secret,algorithms=["HS256"]); u=s.get(User,UUID(p["sub"]))
 except (JWTError,ValueError,KeyError): u=None
 if not u or not u.is_active: raise HTTPException(401,"Invalid token")
 return u
def owned(i,u,s):
 x=s.scalar(select(Upload).where(Upload.id==i,Upload.user_id==u.id))
 if not x: raise HTTPException(404,"Upload not found")
 return x
def require_role(*roles):
 def dependency(u=Depends(user)):
  if u.role not in roles: raise HTTPException(403,"Insufficient permissions")
  return u
 return dependency
def storage(): return boto3.client("s3",endpoint_url=settings.s3_endpoint_url,region_name=settings.s3_region,aws_access_key_id=settings.s3_access_key_id,aws_secret_access_key=settings.s3_secret_access_key,config=BotoConfig(signature_version="s3v4"))
class Login(BaseModel): login:str; password:str
class UserCreate(BaseModel): login:str; password:str; role:str="doctor"; firstName:str; lastName:str; patronymic:str|None=None; workplace:str|None=None
class UserUpdate(BaseModel): password:str|None=None; role:str|None=None; firstName:str|None=None; lastName:str|None=None; patronymic:str|None=None; workplace:str|None=None; isActive:bool|None=None
class FileIn(BaseModel): path:str; sizeBytes:int=Field(gt=0)
class UploadIn(BaseModel): folderName:str; files:list[FileIn]=Field(min_length=1)
app=FastAPI(title=settings.app_name)
@app.on_event("startup")
@app.get("/health", tags=["Health"])
def health(): return {"status":"ok"}
@app.post("/api/v1/auth/login", tags=["Auth"])
def login(b:Login,s:Session=Depends(db)):
 u=s.scalar(select(User).where(User.login==b.login))
 if not u or not u.is_active or not pwd.verify(b.password,u.password_hash): raise HTTPException(401,"Invalid login or password")
 u.last_login_at=datetime.now(timezone.utc); t=new_access_token(u.id); raw=issue_refresh(u,s)
 response=Response(content=__import__('json').dumps({"accessToken":t,"expiresIn":settings.jwt_ttl_minutes*60,"user":{"id":str(u.id),"firstName":dec(u.first_name_enc),"lastName":dec(u.last_name_enc)}}),media_type="application/json")
 response.set_cookie("refresh_token",raw,httponly=True,secure=True,samesite="lax",max_age=30*24*3600,path="/api/v1/auth"); return response
@app.get("/api/v1/me", tags=["Auth"])
def me(u=Depends(user)): return {"id":str(u.id),"login":u.login,"firstName":dec(u.first_name_enc),"lastName":dec(u.last_name_enc)}
@app.get("/api/v1/users", tags=["Users"])
def users(u=Depends(require_role("admin")),s:Session=Depends(db)):
 return {"items":[{"id":str(x.id),"login":x.login,"role":x.role,"isActive":x.is_active,"firstName":dec(x.first_name_enc),"lastName":dec(x.last_name_enc),"workplace":dec(x.workplace_enc) if x.workplace_enc else None} for x in s.scalars(select(User).order_by(User.created_at.desc())).all()]}
@app.post("/api/v1/users",status_code=201,tags=["Users"])
def create_user(b:UserCreate,u=Depends(require_role("admin")),s:Session=Depends(db)):
 if s.scalar(select(User).where(User.login==b.login)): raise HTTPException(409,"Login already exists")
 x=User(login=b.login,password_hash=pwd.hash(b.password),role=b.role,first_name_enc=enc(b.firstName),last_name_enc=enc(b.lastName),patronymic_enc=enc(b.patronymic) if b.patronymic else None,workplace_enc=enc(b.workplace) if b.workplace else None); s.add(x); s.commit(); s.refresh(x); return {"id":str(x.id),"login":x.login,"role":x.role,"isActive":x.is_active}
@app.get("/api/v1/users/{user_id}",tags=["Users"])
def get_user(user_id:UUID,u=Depends(require_role("admin")),s:Session=Depends(db)):
 x=s.get(User,user_id)
 if not x: raise HTTPException(404,"User not found")
 return {"id":str(x.id),"login":x.login,"role":x.role,"isActive":x.is_active,"firstName":dec(x.first_name_enc),"lastName":dec(x.last_name_enc),"patronymic":dec(x.patronymic_enc) if x.patronymic_enc else None,"workplace":dec(x.workplace_enc) if x.workplace_enc else None}
@app.patch("/api/v1/users/{user_id}",tags=["Users"])
def update_user(user_id:UUID,b:UserUpdate,u=Depends(require_role("admin")),s:Session=Depends(db)):
 x=s.get(User,user_id)
 if not x: raise HTTPException(404,"User not found")
 if b.role is not None: x.role=b.role
 if b.isActive is not None: x.is_active=b.isActive
 if b.password is not None: x.password_hash=pwd.hash(b.password)
 for field, value in (("first_name_enc",b.firstName),("last_name_enc",b.lastName),("patronymic_enc",b.patronymic),("workplace_enc",b.workplace)):
  if value is not None: setattr(x,field,enc(value))
 x.updated_at=datetime.now(timezone.utc); s.commit(); return {"id":str(x.id),"login":x.login,"role":x.role,"isActive":x.is_active}
@app.delete("/api/v1/users/{user_id}",status_code=204,tags=["Users"])
def deactivate_user(user_id:UUID,u=Depends(require_role("admin")),s:Session=Depends(db)):
 x=s.get(User,user_id)
 if not x: raise HTTPException(404,"User not found")
 if x.id==u.id: raise HTTPException(400,"Admin cannot deactivate itself")
 x.is_active=False; x.updated_at=datetime.now(timezone.utc); s.commit(); return Response(status_code=204)
@app.post("/api/v1/auth/refresh",tags=["Auth"])
def refresh(refresh_token: str | None = Cookie(default=None),s:Session=Depends(db)):
 if not refresh_token: raise HTTPException(401,"Refresh token required")
 session=s.scalar(select(RefreshSession).where(RefreshSession.token_hash==token_hash(refresh_token))); now=datetime.now(timezone.utc)
 if not session or session.revoked_at or session.expires_at<=now: raise HTTPException(401,"Invalid refresh token")
 session.revoked_at=now; raw=issue_refresh(s.get(User,session.user_id),s); response=Response(content=__import__('json').dumps({"accessToken":new_access_token(session.user_id),"expiresIn":settings.jwt_ttl_minutes*60}),media_type="application/json"); response.set_cookie("refresh_token",raw,httponly=True,secure=True,samesite="lax",max_age=30*24*3600,path="/api/v1/auth"); return response
@app.post("/api/v1/auth/logout",status_code=204,tags=["Auth"])
def logout(refresh_token: str | None = Cookie(default=None),s:Session=Depends(db)):
 if refresh_token:
  session=s.scalar(select(RefreshSession).where(RefreshSession.token_hash==token_hash(refresh_token)))
  if session: session.revoked_at=datetime.now(timezone.utc); s.commit()
 response=Response(status_code=204); response.delete_cookie("refresh_token",path="/api/v1/auth"); return response
@app.post("/api/v1/uploads",status_code=201,tags=["Uploads"])
def create(b:UploadIn,u=Depends(require_role("doctor","admin")),s:Session=Depends(db)):
 total=sum(x.sizeBytes for x in b.files)
 if total>settings.max_upload_bytes: raise HTTPException(413,"Upload is too large")
 if len({x.path for x in b.files})!=len(b.files): raise HTTPException(400,"Duplicate paths")
 for x in b.files:
  p=PurePosixPath(x.path)
  if p.is_absolute() or ".." in p.parts or not x.path.lower().endswith((".dcm",".nii",".nii.gz")): raise HTTPException(415,"Unsupported file type or path")
 up=Upload(user_id=u.id,folder_name=b.folderName,expected_file_count=len(b.files),expected_bytes=total); s.add(up); s.flush(); out=[]
 for x in b.files:
  fid=uuid4(); key=f"uploads/{u.id}/{up.id}/{fid}"; s.add(UploadFile(id=fid,upload_id=up.id,relative_path=x.path,size_bytes=x.sizeBytes,object_key=key)); url=storage().generate_presigned_url("put_object",Params={"Bucket":settings.s3_bucket,"Key":key,"ContentType":"application/octet-stream"},ExpiresIn=settings.presign_ttl_seconds); out.append({"fileId":str(fid),"path":x.path,"uploadUrl":url,"method":"PUT"})
 s.commit(); return {"uploadId":str(up.id),"status":"pending","files":out}
@app.get("/api/v1/uploads",tags=["Uploads"])
def listing(u=Depends(require_role("doctor","admin")),s:Session=Depends(db)): return {"items":[{"uploadId":str(x.id),"folderName":x.folder_name,"status":x.status,"createdAt":x.created_at} for x in s.scalars(select(Upload).where(Upload.user_id==u.id)).all()]}
@app.get("/api/v1/uploads/{i}",tags=["Uploads"])
def get(i:UUID,u=Depends(require_role("doctor","admin")),s:Session=Depends(db)):
 x=owned(i,u,s); fs=s.scalars(select(UploadFile).where(UploadFile.upload_id==i)).all(); return {"uploadId":str(i),"folderName":x.folder_name,"status":x.status,"expectedFileCount":x.expected_file_count,"files":[{"fileId":str(f.id),"path":f.relative_path,"status":f.status,"sizeBytes":f.size_bytes} for f in fs]}
@app.post("/api/v1/uploads/{i}/complete",tags=["Uploads"])
def complete(i:UUID,u=Depends(require_role("doctor","admin")),s:Session=Depends(db)):
 x=owned(i,u,s); fs=s.scalars(select(UploadFile).where(UploadFile.upload_id==i)).all()
 for f in fs:
  try: h=storage().head_object(Bucket=settings.s3_bucket,Key=f.object_key); f.actual_size_bytes=h["ContentLength"]; f.etag=h.get("ETag"); f.verified_at=datetime.now(timezone.utc); f.status="uploaded" if h["ContentLength"]==f.size_bytes else "rejected"
  except Exception: f.status="pending"
 if any(f.status!="uploaded" for f in fs): raise HTTPException(409,"UPLOAD_INCOMPLETE")
 x.uploaded_file_count=len(fs); x.uploaded_bytes=sum(f.actual_size_bytes or 0 for f in fs); x.completed_at=datetime.now(timezone.utc); x.last_activity_at=x.completed_at; x.status="saved"; s.commit(); return {"uploadId":str(i),"status":"saved"}
