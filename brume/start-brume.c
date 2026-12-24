#include <windows.h>
#include <strsafe.h>

static int fail(const WCHAR* message) {
  MessageBoxW(NULL, message, L"Brume", MB_OK | MB_ICONERROR);
  return 1;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args,
                    int show) {
  static WCHAR directory[32768], executable[32768], command[32768];
  DWORD length = GetModuleFileNameW(NULL, directory, ARRAYSIZE(directory));
  WCHAR* name = length && length < ARRAYSIZE(directory)
                    ? wcsrchr(directory, L'\\')
                    : NULL;
  if (!name) {
    return fail(L"Cannot locate the Brume folder.");
  }
  *name = 0;
  if (FAILED(StringCchCatW(directory, ARRAYSIZE(directory), L"\\Browser")) ||
      FAILED(StringCchPrintfW(executable, ARRAYSIZE(executable),
                              L"%ls\\firefox.exe", directory)) ||
      FAILED(StringCchPrintfW(command, ARRAYSIZE(command), L"\"%ls\" %ls",
                              executable, args))) {
    return fail(L"The Brume path or command line is too long.");
  }

  STARTUPINFOW startup = {.cb = sizeof(startup)};
  PROCESS_INFORMATION process;
  if (!CreateProcessW(executable, command, NULL, NULL, FALSE, 0, NULL,
                      directory, &startup, &process)) {
    return fail(
        L"Cannot open Brume. Extract the entire package to a writable folder "
        L"and keep Brume.exe next to the Browser folder.");
  }
  CloseHandle(process.hThread);
  DWORD status = 1;
  if (WaitForSingleObject(process.hProcess, INFINITE) == WAIT_OBJECT_0) {
    GetExitCodeProcess(process.hProcess, &status);
  }
  CloseHandle(process.hProcess);
  return status;
}
