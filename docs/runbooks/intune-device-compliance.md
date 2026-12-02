# Intune Device Enrollment and Compliance

> Contoso internal runbook (fictional). UI steps not verified against current vendor documentation.

## Overview
All Contoso laptops are enrolled in Microsoft Intune. A device must be compliant to access email, Teams and SharePoint. Non-compliant devices are blocked by Conditional Access.

## Compliance requirements
A device is compliant when all of these are true:
- Disk encryption (BitLocker) is turned on.
- Windows is on a supported version and updated within the last 30 days.
- Microsoft Defender antivirus is on and signatures are current.
- The firewall is on.
- A screen lock of 15 minutes or less is set.

## I cannot access email or Teams on my laptop
The most common cause is that the laptop is marked non-compliant. Check in order:
1. Open Settings, Accounts, Access work or school, select your account and choose Info, then Sync.
2. Install pending Windows updates and restart.
3. Confirm BitLocker is on under Device encryption.
4. Wait 15 to 30 minutes after fixing an issue for the compliance status to refresh.
5. If the device is still blocked, raise a ticket with your laptop name. The Service Desk can look up the device's compliance state.

## Enroll a new laptop
1. Connect to the internet during first setup and sign in with your work account.
2. Windows Autopilot enrolls the device and installs the standard apps. This takes 30 to 60 minutes.
3. Do not turn off the laptop during enrollment.
4. Restart when prompted and sign in again.

## Device shows "Not enrolled"
Go to Settings, Accounts, Access work or school, disconnect and reconnect your work account. If that fails, contact the Service Desk because the device may need to be re-registered.

## Lost or stolen laptop
Report it immediately to the Service Desk and security@contoso.example. The device will be locked and wiped remotely.
