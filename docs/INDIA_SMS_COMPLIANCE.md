# Indian Homes Properties — India SMS & DLT Compliance Onboarding Guide

This document describes the telecom compliance and provider onboarding steps required before enabling real production SMS OTP delivery in India.

> **Important:** Real SMS delivery is **not** production-ready until DLT registration, Principal Entity ID, Sender Header, OTP Content Template, and SMS provider credentials are approved and configured in the deployment environment.

---

## 1. TRAI DLT Registration Checklist (India)

All transactional / OTP SMS traffic to Indian `+91` mobile numbers must comply with TRAI Telecom Commercial Communications Customer Preference Regulations (TCCCPR 2018):

1. **Principal Entity (PE) Registration**
   - Register **RSR Technologies / Indian Homes Properties** on an Indian telecom DLT portal (e.g., Airtel DLT, Jio Trueconnect, Vilpower, BSNL, or PingConnect).
   - Obtain the **Principal Entity ID (`SMS_ENTITY_ID`)**.
2. **Sender Header (Sender ID) Approval**
   - Register a 6-character alphabetic header (Service Implicit / Transactional), e.g. `INDHOM`.
   - Set `SMS_SENDER_ID=INDHOM` once approved.
3. **OTP Content Template Approval**
   - Register a **Service Implicit** template for OTP authentication, for example:
     ```text
     Your Indian Homes Properties verification OTP is {#var#}. Valid for 5 minutes. Do not share this code with anyone. - RSR Technologies
     ```
   - Obtain the **DLT Content Template ID (`SMS_DLT_TEMPLATE_ID`)**.
   - Map this DLT Template ID in your SMS gateway dashboard (MSG91 or 2Factor) to obtain `SMS_TEMPLATE_ID`.
4. **PE–TM Chain Binding**
   - Bind your Principal Entity to your Telemarketer (MSG91 or 2Factor) in the DLT portal (mandatory under TRAI PE–TM chain rules).
5. **User Consent & Messaging Rules**
   - The registration screen explicitly captures user consent to Terms & Conditions, Privacy Policy, and one-time SMS verification delivery.
   - OTP messages contain only the 6-digit code and expiry window — never promotional content.

---

## 2. Supported SMS Providers (Provider-Agnostic Layer)

Switch providers solely via environment variables — zero code changes required.

### Option A: MSG91 (`SMS_PROVIDER=msg91`)
- Create an account at [msg91.com](https://msg91.com/), link your DLT PE ID & Sender ID, and create an OTP v5 template containing `##OTP##`.
- Set environment variables:
  - `SMS_PROVIDER=msg91`
  - `SMS_AUTH_KEY=<MSG91 Auth Key>`
  - `SMS_TEMPLATE_ID=<MSG91 OTP Template ID>`
  - `SMS_SENDER_ID=<Approved 6-char DLT Header>`
  - `SMS_ENTITY_ID=<DLT Principal Entity ID>`
  - `SMS_DLT_TEMPLATE_ID=<DLT Content Template ID>`
- Optional DLR Webhook URL: `POST https://<your-domain>/api/v1/sms/webhooks/msg91` with header `X-Webhook-Secret: <SMS_WEBHOOK_SECRET>`.

### Option B: 2Factor (`SMS_PROVIDER=2factor`)
- Create an account at [2factor.in](https://2factor.in/), link your DLT PE ID & Sender ID, and register your approved custom OTP template name.
- Set environment variables:
  - `SMS_PROVIDER=2factor`
  - `SMS_API_KEY=<2Factor API Key>`
  - `SMS_TEMPLATE_ID=<2Factor Approved Template Name>`
  - `SMS_SENDER_ID=<Approved 6-char DLT Header>`
  - `SMS_ENTITY_ID=<DLT Principal Entity ID>`
  - `SMS_DLT_TEMPLATE_ID=<DLT Content Template ID>`
- Optional DLR Webhook URL: `POST https://<your-domain>/api/v1/sms/webhooks/2factor` with header `X-Webhook-Secret: <SMS_WEBHOOK_SECRET>`.

---

## 3. Required Backend Environment Variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | **Yes (Prod)** | Persistent PostgreSQL URL (e.g., Neon/Supabase/Render Postgres). Never use ephemeral SQLite in production. |
| `SECRET_KEY` | **Yes** | 64-char cryptographically random hex string for JWT signing. |
| `OTP_HASH_SECRET` | **Yes (Prod)** | 64-char cryptographically random hex string dedicated to keyed HMAC-SHA256 OTP hashing. |
| `SMS_PROVIDER` | **Yes** | `msg91` or `2factor` (`mock` is strictly blocked outside `APP_ENV=test`). |
| `SMS_AUTH_KEY` / `SMS_API_KEY` | **Yes** | Provider API/Auth key (never commit to Git). |
| `SMS_TEMPLATE_ID` | **Yes (MSG91)** | Provider-mapped DLT OTP template ID/name. |
| `SMS_SENDER_ID` | **Yes (India)** | Approved 6-char DLT Sender Header (e.g. `INDHOM`). |
| `SMS_ENTITY_ID` | **Yes (India)** | TRAI DLT Principal Entity ID. |
| `SMS_DLT_TEMPLATE_ID` | Recommended | TRAI DLT Content Template ID. |
| `SMS_WEBHOOK_SECRET` | Recommended | Shared secret for verifying provider DLR callbacks. |
| `OTP_EXPIRY_SECONDS` | Optional | Default `300` (5 minutes). |
| `OTP_RESEND_COOLDOWN` | Optional | Default `60` (60 seconds). |
| `OTP_MAX_ATTEMPTS` | Optional | Default `5`. |
| `COOKIE_SECURE` | **Yes (Prod)** | `true` for HTTPS-only cookies. |
| `BOOTSTRAP_SUPERADMIN_MOBILE` | Optional | Initial `+91` Super Admin mobile number for first-time OTP bootstrap. |
