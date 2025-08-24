# Permanent Mail Bot — v3 (per your latest spec)

- Two-step delete flow (confirm dialog like your screenshot).
- Removed from UI & code: claim-by-typing, ownership key, claim-with-key.
- Start screen: Contact buttons — Admin (@CryptoJailoR) and Backup (@CryptoJailoRContacTBot).
- Formatting: most texts bold/quoted; **emails, usernames, OTPs** in `monospace`.
- Admin-only metrics: per-user **daily OTP count** (hidden from users) → `/otpstat`.
- Admin safe: hidden `/admin <PIN>`; allowed: `/broadcast`, `/ban`, `/unban`, `/otpstat`. No purge.
