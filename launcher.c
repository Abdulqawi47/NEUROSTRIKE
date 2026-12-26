/* A tiny Windows launcher for the bundled CPython runtime. */
#include <windows.h>
#include <wchar.h>
#include <stdio.h>
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR cmd, int show) {
    WCHAR folder[32768], executable[32768], script[32768], args[32768];
    DWORD len=GetModuleFileNameW(NULL,folder,32768);
    if (!len || len>=32768) return 1;
    WCHAR *slash=wcsrchr(folder,L'\\');
    if (!slash) return 1;
    *slash=L'\0';
    if (swprintf(executable,32768,L"%ls\\runtime\\pythonw.exe",folder)<0 ||
        swprintf(script,32768,L"%ls\\launch.pyw",folder)<0 ||
        swprintf(args,32768,L"\"%ls\" \"%ls\"",executable,script)<0) return 1;
    STARTUPINFOW si={0}; PROCESS_INFORMATION pi={0};
    si.cb=sizeof(si);
    if (!CreateProcessW(executable,args,NULL,NULL,FALSE,CREATE_NO_WINDOW,NULL,folder,&si,&pi)) {
        MessageBoxW(NULL,L"Unable to launch NEUROSTRIKE. Extract the entire ZIP first. You can also use PLAY.bat for diagnostics.",L"NEUROSTRIKE",MB_OK|MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
    return 0;
}
