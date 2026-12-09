#include "check.h"

int main() {
    test_link();
    test_phy();
    test_mac();
    test_device();
    test_controller();
    test_grouping();
    test_host();
#ifdef DDBUS_SIM_TESTS
    test_sim();
#endif
    printf("%d checks passed, %d failed\n", testcheck::passes(), testcheck::failures());
    return testcheck::failures() ? 1 : 0;
}
