@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo 未找到 Python。请先安装 Python 3.10 或更高版本。
  pause
  exit /b 1
)

if not exist .venv-build (
  echo 正在创建打包环境...
  python -m venv .venv-build
)

call .venv-build\Scripts\activate.bat

echo 正在安装桌面版依赖...
pip install -r requirements-desktop.txt
pip install pyinstaller

echo 正在打包...
python -m PyInstaller --noconfirm --clean mathcoach.spec

if errorlevel 1 (
  echo 打包失败，请查看上面的错误信息。
  pause
  exit /b 1
)

echo.
echo 打包完成：dist\mathcoach\mathcoach.exe
echo 正在生成发布压缩包...
powershell -NoProfile -Command "Compress-Archive -Path 'dist\mathcoach\*' -DestinationPath 'dist\mathcoach-win64.zip' -Force"
echo 发布包：dist\mathcoach-win64.zip
echo 把压缩包上传到 GitHub Release 即可。
pause
