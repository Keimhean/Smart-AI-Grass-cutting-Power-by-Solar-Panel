# Raspberry Pi Smart Grass Cutting Dashboard with Telegram Integration

## ពិពណ៌នា
Project demo ដែលប្រើ Raspberry Pi 4 + OpenCV + Flask + Telegram Bot  
- ដំណើរការកាត់ស្មៅដោយស្វ័យប្រវត្តិ ពិនិត្យពណ៌បៃតង realtime  
- បង្ហាញ Dashboard វីដេអូ ផ្ដល់ព័ត៌មានម៉ូទ័រ និង % បៃតង  
- បញ្ជាម៉ូទ័រពី Web UI និង Telegram bot  
- ផ្ញើការជូនដំណឹងទៅ Telegram

## ការដំឡើង

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3-pip python3-opencv libatlas-base-dev -y
pip3 install flask requests pyserial numpy

