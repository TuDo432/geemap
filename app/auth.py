"""Phân quyền 3 cấp: Khách (user) · Thành viên (member, đăng ký + Admin duyệt) · Admin (tài khoản trong .env).

Cookie phiên ký HMAC + middleware chặn ngay ở backend. Mặc định TỪ CHỐI:
  - Khách     : chỉ GET trong USER_GET
  - Thành viên: GET trong USER_GET + MEMBER_GET (thống kê, biểu đồ, xuất bản đồ/GeoTIFF, tra lịch sử)
  - Admin     : tất cả (quét dữ liệu, tự động hóa, kiểm chứng, báo cáo, quản lý người dùng)
Thành viên bị khóa/xóa sẽ mất quyền trong vòng ~30 giây (kiểm tra lại CSDL, có cache).
"""
import base64, hashlib, hmac, json, os, re, secrets, time
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from .db import engine, fixkeys   # import trước để load_dotenv() chạy xong rồi mới đọc env

SECRET = (os.getenv("AUTH_SECRET") or secrets.token_hex(32)).encode()   # thiếu -> phiên mất khi restart
ADMIN_USER = os.getenv("ADMIN_USER", "")
ADMIN_HASH = os.getenv("ADMIN_PASS_HASH", "")
TTL = int(os.getenv("SESSION_HOURS", "8")) * 3600
COOKIE = "webgis_session"
SAFE = ("GET", "HEAD", "OPTIONS")

USER_GET = ("/api/map", "/api/classes", "/api/timeseries", "/api/monthly", "/api/scan/status")
MEMBER_GET = ("/api/stats/", "/api/charts/", "/api/images", "/api/image/", "/api/history", "/api/run",
              "/api/geotiff", "/api/cartomap", "/api/ml/")

STATUS = ("CHO_DUYET", "DA_DUYET", "TU_CHOI", "KHOA")
USER_RE = re.compile(r"^[A-Za-z0-9_.]{4,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

router = APIRouter()


# ---------- mật khẩu + token ----------
def hash_pw(pw: str) -> str:
    salt = os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200000).hex()
    return f"pbkdf2:200000:{salt}:{h}"


def _check_pw(pw, stored):
    try:
        _, it, salt, h = stored.split(":")
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(it)).hex()
        return hmac.compare_digest(calc, h)
    except Exception:
        return False


DUMMY_HASH = hash_pw("dummy-" + secrets.token_hex(8))   # so khớp giả khi tên không tồn tại -> thời gian phản hồi đều nhau


def _sign(b: bytes):
    return hmac.new(SECRET, b, hashlib.sha256).hexdigest()


def _token(user, role):
    p = base64.urlsafe_b64encode(json.dumps({"u": user, "r": role, "e": int(time.time()) + TTL}).encode())
    return p.decode() + "." + _sign(p)


_MCACHE = {}


def _member_ok(u):
    """Thành viên còn ở trạng thái DA_DUYET không (cache 30 giây)."""
    h = _MCACHE.get(u)
    if h and time.time() - h[0] < 30:
        return h[1]
    try:
        with engine.connect() as c:
            st = c.execute(text("SELECT Trang_Thai FROM TaiKhoan WHERE lower(Ten_DangNhap)=lower(:u)"), dict(u=u)).scalar()
    except Exception:
        st = None
    ok = st == "DA_DUYET"
    _MCACHE[u] = (time.time(), ok)
    return ok


def get_role(request: Request):
    """-> ('admin'|'member'|'user', tên). Không có cookie / cookie sai / hết hạn = ('user', None)."""
    t = request.cookies.get(COOKIE)
    if not t or "." not in t:
        return "user", None
    p, sig = t.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sign(p.encode())):
        return "user", None
    try:
        d = json.loads(base64.urlsafe_b64decode(p))
    except Exception:
        return "user", None
    if d.get("e", 0) <= time.time():
        return "user", None
    role, u = d.get("r", "admin"), d.get("u")        # token cũ (chưa có "r") chỉ do Admin có
    if role == "admin":
        return "admin", u
    if role == "member" and u and _member_ok(u):
        return "member", u
    return "user", None


# ---------- chống dò mật khẩu / spam đăng ký ----------
_FAIL, _REG = {}, {}


def _locked(ip):
    n, t = _FAIL.get(ip, (0, 0))
    if n >= 5 and time.time() - t < 60:
        return True
    if n >= 5:
        _FAIL.pop(ip, None)
    return False


def _fail(ip):
    n, _ = _FAIL.get(ip, (0, 0))
    _FAIL[ip] = (n + 1, time.time())


def _audit(request, action):
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO NhatKy_ThaoTac(HanhDong,DiaChi_IP) VALUES(:a,:ip)"),
                      dict(a=action[:100], ip=request.client.host if request.client else None))
    except Exception:
        pass


def _ip(request):
    return request.client.host if request.client else "?"


# ---------- đăng ký / đăng nhập ----------
class LoginIn(BaseModel):
    username: str = ""
    password: str = ""


class RegisterIn(BaseModel):
    username: str
    password: str
    full_name: str
    email: str = ""
    org: str = ""
    reason: str = ""


@router.post("/api/auth/register", status_code=201)
def register(body: RegisterIn, request: Request):
    ip, now = _ip(request), time.time()
    hist = [t for t in _REG.get(ip, []) if now - t < 3600]
    if len(hist) >= 5:
        raise HTTPException(429, "Đăng ký quá nhiều lần, thử lại sau.")
    u, name = body.username.strip(), body.full_name.strip()
    if not USER_RE.match(u):
        raise HTTPException(400, "Tên đăng nhập 4–30 ký tự: chữ, số, dấu chấm, gạch dưới.")
    if ADMIN_USER and u.lower() == ADMIN_USER.lower():
        raise HTTPException(409, "Tên đăng nhập đã tồn tại.")
    if len(body.password) < 8 or len(body.password) > 100:
        raise HTTPException(400, "Mật khẩu từ 8 đến 100 ký tự.")
    if not (2 <= len(name) <= 100):
        raise HTTPException(400, "Vui lòng nhập họ tên.")
    if body.email and not EMAIL_RE.match(body.email.strip()):
        raise HTTPException(400, "Email không hợp lệ.")
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO TaiKhoan(Ten_DangNhap,Mat_Khau_Hash,Ho_Ten,Email,Don_Vi,Ly_Do) "
                           "VALUES(:u,:h,:n,:e,:o,:r)"),
                      dict(u=u, h=hash_pw(body.password), n=name, e=body.email.strip()[:150] or None,
                           o=body.org.strip()[:150] or None, r=body.reason.strip()[:500] or None))
    except IntegrityError:
        raise HTTPException(409, "Tên đăng nhập đã tồn tại.")
    except Exception:
        raise HTTPException(500, "Không ghi được tài khoản (đã chạy sql/webgis_schema.sql chưa?)")
    _REG[ip] = hist + [now]
    _audit(request, f"Đăng ký tài khoản: {u}")
    return {"ok": True, "detail": "Đã gửi yêu cầu. Tài khoản sẽ dùng được sau khi Admin duyệt."}


@router.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    ip, u = _ip(request), body.username.strip()
    if _locked(ip):
        raise HTTPException(429, "Đăng nhập sai quá nhiều lần, thử lại sau 1 phút")
    cookie = lambda user, role: response.set_cookie(COOKIE, _token(user, role), max_age=TTL, httponly=True,
                                                    samesite="lax", secure=os.getenv("COOKIE_SECURE") == "1")
    # 1) Admin (.env)
    if ADMIN_USER and ADMIN_HASH and hmac.compare_digest(u.lower().encode(), ADMIN_USER.lower().encode()):
        if not _check_pw(body.password, ADMIN_HASH):
            _fail(ip); _audit(request, "Đăng nhập Admin THẤT BẠI")
            raise HTTPException(401, "Sai tài khoản hoặc mật khẩu")
        _FAIL.pop(ip, None)
        cookie(u, "admin"); _audit(request, "Đăng nhập Admin")
        return {"role": "admin"}
    # 2) Thành viên (CSDL)
    try:
        with engine.connect() as c:
            row = c.execute(text("SELECT Ten_DangNhap,Mat_Khau_Hash,Trang_Thai,Ho_Ten FROM TaiKhoan "
                                 "WHERE lower(Ten_DangNhap)=lower(:u)"), dict(u=u)).first()
    except Exception:
        raise HTTPException(503, "Chưa có bảng TaiKhoan (chạy sql/webgis_schema.sql).")
    ok_p = _check_pw(body.password, row[1] if row else DUMMY_HASH)
    if not row or not ok_p:
        _fail(ip); _audit(request, "Đăng nhập thành viên THẤT BẠI")
        raise HTTPException(401, "Sai tài khoản hoặc mật khẩu")
    # chỉ báo trạng thái khi đã đúng mật khẩu (không lộ việc tên có tồn tại)
    msg = {"CHO_DUYET": "Tài khoản đang chờ Admin duyệt.", "TU_CHOI": "Yêu cầu đăng ký đã bị từ chối.",
           "KHOA": "Tài khoản đã bị khóa."}.get(row[2])
    if msg:
        raise HTTPException(403, msg)
    _FAIL.pop(ip, None)
    with engine.begin() as c:
        c.execute(text("UPDATE TaiKhoan SET Lan_DN_Cuoi=NOW() WHERE lower(Ten_DangNhap)=lower(:u)"), dict(u=u))
    cookie(row[0], "member"); _MCACHE[row[0]] = (time.time(), True)
    return {"role": "member", "name": row[3]}


@router.post("/api/auth/logout")        # cũng dùng cho "Tiếp tục với tư cách Khách"
def logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"role": "user"}


@router.get("/api/auth/me")
def me(request: Request):
    role, user = get_role(request)
    return {"role": role, "user": user}


# ---------- quản lý người dùng (chỉ Admin) ----------
def _need_admin(request):
    role, name = get_role(request)
    if role != "admin":
        raise HTTPException(403, "Chỉ dành cho Admin.")
    return name


class PwIn(BaseModel):
    password: str


ACTIONS = {"approve": "DA_DUYET", "reject": "TU_CHOI", "lock": "KHOA", "unlock": "DA_DUYET"}


@router.get("/api/admin/users")
def users(request: Request):
    _need_admin(request)
    with engine.connect() as c:
        rows = c.execute(text("SELECT Ma_TaiKhoan,Ten_DangNhap,Ho_Ten,Email,Don_Vi,Ly_Do,Trang_Thai,Ngay_Dang_Ky,"
                              "Nguoi_Duyet,Ngay_Duyet,Lan_DN_Cuoi FROM TaiKhoan ORDER BY Ngay_Dang_Ky DESC LIMIT 500"))
        return [fixkeys(r._mapping) for r in rows]


@router.post("/api/admin/users/{uid}/password")
def user_password(uid: int, body: PwIn, request: Request):
    adm = _need_admin(request)
    if not (8 <= len(body.password) <= 100):
        raise HTTPException(400, "Mật khẩu từ 8 đến 100 ký tự.")
    with engine.begin() as c:
        n = c.execute(text("UPDATE TaiKhoan SET Mat_Khau_Hash=:h WHERE Ma_TaiKhoan=:i"),
                      dict(h=hash_pw(body.password), i=uid)).rowcount
    if not n:
        raise HTTPException(404, "Không có tài khoản.")
    _audit(request, f"Admin {adm} đặt lại mật khẩu TK#{uid}")
    return {"ok": True}


@router.post("/api/admin/users/{uid}/{action}")
def user_action(uid: int, action: str, request: Request):
    adm = _need_admin(request)
    if action not in ACTIONS:
        raise HTTPException(400, "Thao tác không hợp lệ.")
    with engine.begin() as c:
        row = c.execute(text("UPDATE TaiKhoan SET Trang_Thai=:s,Nguoi_Duyet=:a,Ngay_Duyet=NOW() "
                             "WHERE Ma_TaiKhoan=:i RETURNING Ten_DangNhap"),
                        dict(s=ACTIONS[action], a=adm, i=uid)).first()
    if not row:
        raise HTTPException(404, "Không có tài khoản.")
    _MCACHE.clear()                                  # khóa/từ chối có hiệu lực ngay
    _audit(request, f"Admin {adm}: {action} TK {row[0]}")
    return {"ok": True, "status": ACTIONS[action]}


@router.delete("/api/admin/users/{uid}")
def user_delete(uid: int, request: Request):
    adm = _need_admin(request)
    with engine.begin() as c:
        row = c.execute(text("DELETE FROM TaiKhoan WHERE Ma_TaiKhoan=:i RETURNING Ten_DangNhap"), dict(i=uid)).first()
    if not row:
        raise HTTPException(404, "Không có tài khoản.")
    _MCACHE.clear()
    _audit(request, f"Admin {adm} xóa TK {row[0]}")
    return {"ok": True}


# ---------- middleware: chốt chặn thật ----------
def _deny(msg, code=403):
    return JSONResponse({"detail": msg}, status_code=code)


async def access_guard(request: Request, call_next):
    path, m = request.url.path, request.method
    if path.startswith("/api/") and not path.startswith("/api/auth/"):
        role = get_role(request)[0]
        if role != "admin":
            allowed = USER_GET + (MEMBER_GET if role == "member" else ())
            if m not in SAFE or not path.startswith(allowed):
                return _deny("Tính năng này dành cho Admin." if role == "member" else
                             "Hãy đăng nhập (tài khoản đã được Admin duyệt) để dùng tính năng này.")
    return await call_next(request)
