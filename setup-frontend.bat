@echo off
echo === Setting up frontend directory structure ===

mkdir frontend 2>nul
mkdir frontend\css 2>nul
mkdir frontend\js 2>nul
mkdir frontend\images 2>nul

echo === Copying CSS files ===
copy static\css\*.* frontend\css\ /Y

echo === Copying JS files ===
copy static\js\*.* frontend\js\ /Y

echo === Copying image files ===
copy static\images\*.* frontend\images\ /Y

echo === Frontend setup complete ===
echo Now you can run:
echo docker-compose build
echo docker-compose up -d
pause 