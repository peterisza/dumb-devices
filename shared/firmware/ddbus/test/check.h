// Minimal test helpers (host only).
#pragma once

#include <stdio.h>
#include <stdlib.h>

namespace testcheck {
inline int& failures() {
    static int n = 0;
    return n;
}
inline int& passes() {
    static int n = 0;
    return n;
}
} // namespace testcheck

#define CHECK(cond)                                                                   \
    do {                                                                              \
        if (cond) {                                                                   \
            testcheck::passes()++;                                                        \
        } else {                                                                      \
            testcheck::failures()++;                                                      \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);                \
        }                                                                             \
    } while (0)

#define CHECK_EQ(a, b)                                                                \
    do {                                                                              \
        long long va_ = (long long)(a), vb_ = (long long)(b);                         \
        if (va_ == vb_) {                                                             \
            testcheck::passes()++;                                                        \
        } else {                                                                      \
            testcheck::failures()++;                                                      \
            printf("FAIL %s:%d: %s == %s (%lld != %lld)\n", __FILE__, __LINE__, #a, \
                        #b, va_, vb_);                                                \
        }                                                                             \
    } while (0)

void test_link();
void test_phy();
void test_mac();
void test_device();
void test_sim();
void test_grouping();
void test_host();
void test_controller();
