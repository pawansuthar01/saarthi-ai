import { api, ApiError } from '@/lib/api';
import { setAuthToken, setAuthUser } from '@/lib/auth';

export interface AuthUser {
  id: string;
  phone: string;
  name?: string;
  isNewUser?: boolean;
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

const USE_MOCK_FALLBACK = true;
const MOCK_OTP = '1234';
const MOCK_DELAY_MS = 800;

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function shouldFallback(error: unknown): boolean {
  if (!USE_MOCK_FALLBACK) return false;
  if (error instanceof TypeError || (error as Error)?.name === 'AbortError') return true;
  if (error instanceof ApiError && (error.status === 404 || error.status >= 502)) return true;
  return false;
}

const mockSendOtp = async (phone: string): Promise<SendOtpResponse> => {
  await delay(MOCK_DELAY_MS);
  console.info(`[mock] OTP sent to +91 ${phone} — use ${MOCK_OTP}`);
  return { success: true, message: 'OTP sent successfully' };
};

const mockVerifyOtp = async (phone: string, otp: string): Promise<VerifyOtpResponse> => {
  await delay(MOCK_DELAY_MS);

  if (otp !== MOCK_OTP) {
    throw new ApiError('Invalid OTP. Please try again.', 401);
  }

  return {
    success: true,
    token: `mock-token-${phone}`,
    user: { id: `mock-${phone}`, phone, isNewUser: true },
  };
};

export async function sendOtp(phone: string): Promise<SendOtpResponse> {
  try {
    return await api.post<SendOtpResponse>('/api/auth/send-otp', { phone });
  } catch (error) {
    if (shouldFallback(error)) return mockSendOtp(phone);
    throw error;
  }
}

export async function verifyOtp(phone: string, otp: string): Promise<VerifyOtpResponse> {
  let response: VerifyOtpResponse;

  try {
    response = await api.post<VerifyOtpResponse>('/api/auth/verify-otp', { phone, otp });
  } catch (error) {
    if (shouldFallback(error)) {
      response = await mockVerifyOtp(phone, otp);
    } else {
      throw error;
    }
  }

  setAuthToken(response.token);
  setAuthUser(response.user);

  return response;
}

export async function resendOtp(phone: string): Promise<SendOtpResponse> {
  return sendOtp(phone);
}
