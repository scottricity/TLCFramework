@echo off
rem Builds dec.exe from dec.cpp. Needs Visual Studio's C++ tools (run this from an "x64 Native Tools" prompt)
rem and the Animation Compression Library, which Unreal Engine 5.8 brings. First: set UE=<folder of Unreal Engine 5.8>
if "%UE%"=="" (echo Set UE to the folder of Unreal Engine 5.8 first. & exit /b 1)
set A=%UE%\Engine\Plugins\Animation\ACLPlugin\Source\ThirdParty\acl
cl /nologo /EHsc /O2 /std:c++17 /I"%A%\includes" /I"%A%\external\rtm\includes" "%~dp0dec.cpp" /Fe:"%~dp0dec.exe" /Fo:"%~dp0dec.obj"
