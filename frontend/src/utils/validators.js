export function validateEmail(email) {
  if (!email || !email.trim()) {
    return "Email address is required.";
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
    return "Please enter a valid email address.";
  }
  return null;
}

export function validatePassword(password) {
  if (!password || !password.trim()) {
    return "Password cannot be empty or whitespace-only.";
  }
  return null;
}

export function validateOtp(otp) {
  if (!otp || !/^\d{6}$/.test(otp.trim())) {
    return "Please enter a valid 6-digit OTP.";
  }
  return null;
}
