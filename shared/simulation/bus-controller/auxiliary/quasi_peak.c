/* The detector recurrence used by data-line-emission/scripts/receiver.py. */
#include <stddef.h>

double quasi_peak(const double *envelope, size_t count, size_t periods,
                  double charge, double decay)
{
    double value = 0.0;
    for (size_t period = 0; period < periods; ++period) {
        double sum = 0.0;
        for (size_t sample = 0; sample < count; ++sample) {
            double level = envelope[sample];
            if (level > value)
                value += (level - value) * charge;
            else
                value -= value * decay;
            sum += value;
        }
        if (period + 1 == periods)
            return sum / count;
    }
    return 0.0;
}
