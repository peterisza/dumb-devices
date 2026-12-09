/* Minimal libc header for ch32fun without newlib; see string.h. */
#pragma once
#include <stddef.h>
#include <stdarg.h>
#ifdef __cplusplus
extern "C" {
#endif
int printf(const char *format, ...);
int sprintf(char *out, const char *format, ...);
int snprintf(char *out, size_t max, const char *format, ...);
int vsnprintf(char *out, size_t max, const char *format, va_list args);
int puts(const char *s);
int putchar(int c);
#ifdef __cplusplus
}
#endif
