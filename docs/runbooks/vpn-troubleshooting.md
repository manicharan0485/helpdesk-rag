# VPN Troubleshooting

> Contoso internal runbook (fictional). UI steps not verified against current vendor documentation.

## Overview
Contoso staff connect to the corporate network with the Contoso VPN profile pushed by Intune. This runbook covers connection failures from home or hotel networks.

## Error 809: the network connection between your computer and the VPN server could not be established
Error 809 usually means the VPN traffic is blocked before it reaches the server. This is common on home routers, hotel Wi-Fi and some mobile hotspots, because the L2TP/IPsec tunnel needs UDP ports 500 and 4500.
1. Try a different network, such as a phone hotspot. If it works there, the first network is blocking VPN traffic.
2. Restart your router and reconnect.
3. If you use a home router, enable "VPN passthrough" or "IPsec passthrough" in its settings.
4. If the problem continues on every network, raise a ticket with the Service Desk and include the exact error text and the network type.

## Error 691: access denied because of an unrecognised username or password
1. Sign in with your full work email address, not just your username.
2. Check that your password has not expired by signing in to the Microsoft 365 web portal.
3. If you recently reset your password, lock and unlock your laptop, then reconnect.

## VPN connects but internal sites do not load
1. Disconnect and reconnect the VPN.
2. Flush DNS: open Command Prompt as a normal user and run `ipconfig /flushdns`.
3. Try the site by its full name, for example `intranet.contoso.example`.
4. If only one site fails, raise a ticket naming the site.

## VPN is slow
1. Close video calls and large downloads, then retest.
2. Move closer to the Wi-Fi access point or use a cable.
3. Report persistent slowness to the Service Desk with a speed test result.
