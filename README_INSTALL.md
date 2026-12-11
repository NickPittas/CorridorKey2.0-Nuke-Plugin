# 🚀 CorridorKey 2.0 — Foundry Nuke Plugin Installer & Setup Guide

[English](#english) | [Русский](#русский)

---

<a name="русский"></a>
## 🇷🇺 Руководство по установке и распространению (Русский)

Автоматический «всё-в-одном» инсталлятор для плагина **CorridorKey 2.0** в Foundry Nuke.  
Позволяет развернуть плагин в один клик на любой рабочей станции без ручной настройки Python, библиотек и весов нейросети.

### 📋 Системные требования
1. **Операционная система:** Windows 10 / 11 (64-bit)
2. **Видеокарта:** NVIDIA RTX (рекомендуется от 8 ГБ VRAM) с поддержкой CUDA
3. **Python:** 3.12 (64-bit).  
   *(Если подходящий Python отсутствует, инсталлятор **сам автоматически скачает** чистый портативный 64-битный Python 3.12!)*
4. **Foundry Nuke:** Nuke 13, 14, 15 или новее
5. **Дисковое пространство:** ~12–15 ГБ свободного места (для изолированного venv, PyTorch с CUDA и ~5 ГБ весов моделей)
6. **Интернет:** требуется во время первой установки для загрузки пакетов и моделей.

---

### 📦 Способы установки

#### Вариант 1. Через нативный Windows MSI-инсталлятор (Рекомендуется)
1. Дважды кликните по файлу **`CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.msi`**.
2. В мастере установки выберите желаемую папку (по умолчанию: `%LOCALAPPDATA%\Programs\CorridorKey 2.0`).  
   *(Установка не требует прав администратора).*
3. В финальном окне мастера оставьте галочку **"Launch CorridorKey 2.0 Setup & Download AI Models now"** и нажмите **Finish**.
4. Откроется окно настройки, которое автоматически установит PyTorch CUDA, зависимости, скачает веса нейросетей (~5 ГБ) и зарегистрирует плагин в Nuke.
5. Запустите Foundry Nuke — плагин готов к работе!

#### Вариант 2. Через портативный архив (1-click install.bat)
1. Распакуйте архив `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.zip` в любую папку.
2. Запустите файл **`install.bat`**.
3. Инсталлятор выполнит все необходимые шаги в фоновом/терминальном режиме.

---

### 🎬 Как работать в Nuke

1. В левой панели нод Nuke (Nodes Toolbar) нажмите на иконку **CorridorKey** -> **CorridorKey 2.0** (или нажмите `Tab` в графе и начните вводить `CorridorKey`).
2. Подключите вход **Source** к вашему футажу (зелёный/синий экран).
3. *(Опционально)* Подключите вход **Hint** к грубой маске, ротоскопу или гарбидж-матте.
4. В панели свойств ноды нажмите кнопку **`Launch GUI`**.
5. В открывшемся окне Studio:
   - Нажмите **⚡ Test Current Frame**, чтобы за 3 секунды оценить кеинг на текущем кадре.
   - Настройте силу деспилла (**Despill Strength**), режим хинтов и VRAM профиль.
   - Сравните До и После с помощью интерактивного ползунка **Wipe Tool**.
   - Нажмите **RENDER FULL SEQUENCE** для финального просчета.
6. При закрытии окна просчитанные OpenEXR-последовательности (`Cutout`, `Alpha`, `FG`) автоматически появятся прямо под нодой в виде нод `Read`!

---

### 📤 Как передать плагин коллеге (Легкий инсталлятор)

Чтобы передать плагин другому композеру или на другую студийную машину:
1. Запустите скрипт **`package_dist.bat`** (или `python package_dist.py`).
2. В родительской папке будет создан компактный архив:
   `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.zip`.
   *Скрипт автоматически исключит тяжелые кэши рендеров (`cache/`), временные файлы и репозитории.*
3. Передайте этот zip-архив коллеге. Коллега распаковывает архив и запускает `install.bat`. Всё остальное скачается и настроится само.

---

### 🗑 Как удалить плагин

Если вам потребуется отключить плагин от Nuke:
- Запустите **`uninstall.bat`**. Он аккуратно удалит регистрационные строки из `~/.nuke/init.py` и очистит локальный конфигурационный файл.

---

<br>

<a name="english"></a>
## 🇬🇧 Installation & Distribution Guide (English)

All-in-one automated installer for **CorridorKey 2.0** Foundry Nuke plugin.  
Allows 1-click deployment on any VFX workstation without manual Python environment management or downloading weights manually.

### 📋 System Requirements
1. **OS:** Windows 10 / 11 (64-bit)
2. **GPU:** NVIDIA RTX (8 GB+ VRAM recommended) with CUDA support
3. **Python:** 3.12 (64-bit).  
   *(If compatible Python is missing, the installer automatically downloads a clean portable 64-bit Python 3.12.)*
4. **Foundry Nuke:** Nuke 13, 14, 15 or newer
5. **Disk Space:** ~12–15 GB free disk space (for venv, CUDA PyTorch wheels, and ~5 GB model weights)
6. **Network:** Active internet connection during first install.

---

### 📦 Installation Options

#### Option A: Native Windows MSI Installer (Recommended)
1. Double-click **`CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.msi`**.
2. Select destination directory (default: `%LOCALAPPDATA%\Programs\CorridorKey 2.0`).  
   *(No administrator rights required).*
3. On the final wizard screen, keep **"Launch CorridorKey 2.0 Setup & Download AI Models now"** checked and click **Finish**.
4. The setup window will automatically configure PyTorch CUDA, download the ~5 GB weights, and register the plugin in Nuke.

#### Option B: Portable Archive (1-click install.bat)
1. Unpack `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.zip` into any folder.
2. Double-click **`install.bat`**.
3. Follow the terminal prompt to complete the setup.

---

### 📤 How to Package & Share with Teammates

1. Run **`package_dist.bat`** (or `python package_dist.py`).
2. It generates a clean, ultra-lightweight distribution package:
   `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.zip`.
3. Send this archive to your colleague. They just unzip and double-click `install.bat`!
