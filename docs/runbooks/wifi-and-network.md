# Wi-Fi and Office Network

> Contoso internal runbook (fictional). UI steps not verified against current vendor documentation.

## Overview
Contoso offices provide two wireless networks: **Contoso-Corp** for managed laptops and **Contoso-Guest** for visitors and personal devices.

## Connect to Contoso-Corp
Managed laptops join Contoso-Corp automatically using a certificate pushed by Intune. If the laptop does not connect, restart it and wait two minutes in range of the office. If it still does not connect, check that the device is enrolled and compliant.

## Connect a personal phone or visitor
Use Contoso-Guest. Open a browser, accept the terms, and enter the daily code from reception. Guest access is internet only and cannot reach internal systems. It is limited to 8 hours per session.

## Wi-Fi connected but no internet
1. Turn Wi-Fi off and on.
2. Forget the network and reconnect.
3. Run `ipconfig /release` then `ipconfig /renew` in Command Prompt.
4. Try another device. If other devices also fail, report an office outage to the Service Desk.

## Slow Wi-Fi in a meeting room
Move away from crowded areas, switch to the 5 GHz band if both are listed, and avoid running many video streams. Report persistently slow rooms with the room name and time.

## Wired network ports
Desk network ports are active by default. If a port is dead, test with another cable, then raise a ticket with the port number printed on the wall plate.
