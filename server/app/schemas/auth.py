from pydantic import BaseModel


class AuthUser(BaseModel):
    id: str
    phone: str
    name: str | None = None
    isNewUser: bool = False
    isAdmin: bool = False


class SendOtpRequest(BaseModel):
    phone: str


class SendOtpResponse(BaseModel):
    success: bool
    message: str


class VerifyOtpRequest(BaseModel):
    phone: str
    otp: str


class VerifyOtpResponse(BaseModel):
    success: bool
    token: str
    user: AuthUser
