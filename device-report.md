---
name: Device Compatibility Report
about: Report how GemmaTurbo OS or the universal node overlay runs on your handheld
title: "[Device] <Brand Model> (<vendor-codename>)"
labels: ["device-report"]
assignees: ""
---

## Device Info
- **Brand & Model:**
- **postmarketOS Vendor / Codename:** *(or Android / ROCKNIX / Armbian version)*
- **RAM / Storage:**
- **Install Method:** `ayn-thor` / custom `pmbootstrap` / `gemma-node-overlay` / `Termux`

## Test Checklist
- [ ] Boots cleanly from microSD (or runs overlay/Termux)
- [ ] USB-C link (`10.77.0.2`) or Wi-Fi LAN detected by Gemma Studio
- [ ] Mode Chooser (`:8795`) loads
- [ ] Bottom AI Deck (`/deck`) layout looks clean (`swaymsg -t get_outputs` names below)
- [ ] Clamshell lid close/open behaves properly *(if applicable)*
- [ ] Headless **Screens Off** mode wakes cleanly

## Panel Outputs & Speed
- **`swaymsg -t get_outputs` names:**
- **Measured tokens/sec (`tok/s`):**
- **Notes / Quirks:**
