/* Lanceur de TrailMaster Pro pour Windows : démarre pythonw.exe (dossier python)
   sur app\main.py, à côté de ce .exe, sans fenêtre noire. */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, LPWSTR args, int show) {
    wchar_t dossier[MAX_PATH], py[MAX_PATH], script[MAX_PATH];
    static wchar_t ligne[32768];
    GetModuleFileNameW(NULL, dossier, MAX_PATH);
    wchar_t *fin = wcsrchr(dossier, L'\\'); if (fin) *fin = 0;
    swprintf(py, MAX_PATH, L"%ls\\python\\pythonw.exe", dossier);
    swprintf(script, MAX_PATH, L"%ls\\app\\main.py", dossier);
    if (GetFileAttributesW(py) == INVALID_FILE_ATTRIBUTES || GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES) {
        MessageBoxW(NULL, L"Fichiers du logiciel introuvables : réinstallez TrailMaster Pro.", L"TrailMaster Pro", MB_ICONERROR);
        return 1;
    }
    swprintf(ligne, 32768, L"\"%ls\" -s \"%ls\" %ls", py, script, args ? args : L"");
    SetEnvironmentVariableW(L"PYTHONUTF8", L"1");
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");
    SetEnvironmentVariableW(L"PYTHONPATH", NULL);
    SetEnvironmentVariableW(L"PYTHONHOME", NULL);
    SetEnvironmentVariableW(L"TRAILMASTER_INSTALLATION", L"installateur");
    STARTUPINFOW si = { sizeof(si) }; PROCESS_INFORMATION pi;
    wchar_t appdir[MAX_PATH]; swprintf(appdir, MAX_PATH, L"%ls\\app", dossier);
    if (!CreateProcessW(py, ligne, NULL, NULL, FALSE, 0, NULL, appdir, &si, &pi)) {
        MessageBoxW(NULL, L"TrailMaster Pro n'a pas pu démarrer.", L"TrailMaster Pro", MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return 0;
}
