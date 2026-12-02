# Outlook and Email Issues

> Contoso internal runbook (fictional). Outlook menu names change between versions and have NOT been verified against Microsoft's current documentation.

## Overview
Contoso email runs on Exchange Online. Staff use the Outlook desktop app, Outlook on the web and the Outlook mobile app.

## Outlook keeps asking for a password
1. Check that you have an internet connection and the VPN is not stuck half-connected.
2. Close Outlook completely and reopen it.
3. Sign out of Office apps and sign in again with your work email.
4. If the prompt returns, restart the laptop and try Outlook on the web to confirm your account works.
5. If the web works but the app does not, raise a ticket. The Service Desk will check the device's compliance status.

## Mailbox is full
The standard mailbox limit is 50 GB. To free space, empty Deleted Items, empty Junk Email, and delete large attachments using the search for "size:large". Archive old mail to your online archive if it is enabled for you.

## Cannot send or receive mail
1. Look at the bottom of the Outlook window for "Working Offline" or "Disconnected". If present, turn off Work Offline in the Send/Receive tab.
2. Check Outlook on the web. If mail works there, the issue is local to your Outlook app.
3. Check the Microsoft 365 service status page for an outage.
4. Check the Outbox for a stuck message with a very large attachment. Messages over 25 MB are rejected.

## Add a shared mailbox
Shared mailboxes are added automatically a few hours after access is granted. If it does not appear after 24 hours, ask the mailbox owner to confirm you have access, then raise a ticket.

## Set an out-of-office reply
Open Outlook, choose Automatic Replies, enter an internal and an external message, and set the start and end dates.

## Suspected phishing email
Do not click links or open attachments. Use the Report Message button to report it, then delete it. If you already clicked a link or entered your password, change your password at once and contact security@contoso.example.
