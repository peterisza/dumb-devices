/* Minimal libc headers for building ch32fun with a bare RISC-V GCC (such as
 * Homebrew's riscv64-elf-gcc, which ships without newlib). ch32fun itself
 * provides the functions (weak definitions in ch32fun.c). */
#pragma once
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
size_t strlen(const char *s);
void  *memset(void *dest, int c, size_t n);
void  *memcpy(void *dest, const void *src, size_t n);
int    memcmp(const void *a, const void *b, size_t n);
char  *strncpy(char *d, const char *s, size_t n);
size_t strnlen(const char *s, size_t n);
int    strcmp(const char *l, const char *r);
int    strncmp(const char *l, const char *r, size_t n);
char  *strchr(const char *s, int c);
void  *memmove(void *dest, const void *src, size_t n);
void  *memchr(const void *src, int c, size_t n);
#ifdef __cplusplus
}
#endif
