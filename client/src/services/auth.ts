import { api } from '@/lib/api';
import { setAuthToken, setAuthUser } from '@/lib/auth';

export interface AuthUser {
  id: string;
  phone: string;
  name?: string;
  isNewUser?: boolean;
  isAdmin?: boolean;
}

export interface SendOtpResponse {
  success: boolean;
  message: string;
}

export interface VerifyOtpResponse {
  success: boolean;
  token: string;
  user: AuthUser;
}

export async function sendOtp(phone: string): Promise<SendOtpResponse> {
  return api.post<SendOtpResponse>('/api/auth/send-otp', { phone });
}

export async function verifyOtp(phone: string, otp: string): Promise<VerifyOtpResponse> {
  const response = await api.post<VerifyOtpResponse>('/api/auth/verify-otp', { phone, otp });
  setAuthToken(response.token);
  setAuthUser(response.user);
  return response;
}

export async function resendOtp(phone: string): Promise<SendOtpResponse> {
  return sendOtp(phone);
}
