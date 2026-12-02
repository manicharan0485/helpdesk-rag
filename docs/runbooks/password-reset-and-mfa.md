# Password Reset and Multi-Factor Authentication (MFA)

> Contoso internal runbook (fictional). UI steps not verified against current vendor documentation.

## Overview
Contoso accounts are protected by a password and multi-factor authentication through the Microsoft Authenticator app.

## Reset a forgotten password (self-service)
1. Go to the Contoso sign-in page and select "Forgot my password".
2. Enter your work email and complete the verification prompt.
3. Approve the request in Microsoft Authenticator or enter the code sent to your registered phone.
4. Choose a new password. It must be at least 14 characters and must not reuse your last 10 passwords.
5. Wait about five minutes for the new password to reach all services, then sign in again on your laptop.

## Password expiry
Passwords expire every 180 days. You get an email reminder 14 days before expiry. Change it before expiry from the account security page to avoid being locked out.

## Account locked out
An account locks for 15 minutes after 10 failed sign-in attempts. Wait 15 minutes and try again. If you still cannot sign in, contact the Service Desk, who can verify your identity and unlock the account.

## Set up Microsoft Authenticator on a new phone
1. Install Microsoft Authenticator from your phone's app store.
2. On a computer, open the security info page and sign in.
3. Select "Add sign-in method", choose Authenticator app, and scan the QR code.
4. Approve the test notification.
5. Remove the old phone from your sign-in methods.

## Lost or replaced phone and cannot approve MFA
You cannot reset your own MFA without a working method. Contact the Service Desk. They verify your identity with your manager and issue a temporary access pass valid for one hour.

## Suspicious MFA prompts
If you receive an approval request you did not start, deny it, change your password immediately and report it to the Security team at security@contoso.example.
