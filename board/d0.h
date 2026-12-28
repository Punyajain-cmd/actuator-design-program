#ifndef D0_H
#define D0_H

/* Trip temperatures stay 0 until the dyno writes measured values. */
#define D0_T_START_C 0
#define D0_T_LIMIT_C 0
#define D0_SCREEN_TORQUE_NM 15
#define D0_ADC_OPEN 1000
#define D0_ADC_SHORT 20

typedef struct {
    int torque_x10;
    const char *reason;
} d0_report;

d0_report d0_allowed(int adc_gear, int adc_motor, int temp_gear_c, int temp_motor_c);
void d0_format(int torque_x10, const char *reason, char *line, int line_len);

#endif
