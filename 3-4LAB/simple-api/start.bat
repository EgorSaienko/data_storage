@echo off
echo Installing dependencies...
npm install

echo.
echo Starting Travel Planner API on port 4567...
echo API: http://localhost:4567
echo Health: http://localhost:4567/health
echo.

node server.js
