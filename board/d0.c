/* ATtiny85 reference for the D0 thermal-derate board.
   Allowed torque stays 0 until measured trip temperatures are written.
   This file is the control law. It is not a flashed and witnessed release.
*/
#include "d0.h"

static int sensor_fault(int adc) {
    return adc >= D0_ADC_OPEN || adc <= D0_ADC_SHORT;
}

d0_report d0_allowed(int adc_gear, int adc_motor, int temp_gear_c, int temp_motor_c) {
    d0_report out;
    int temp;
    long span;
    if (sensor_fault(adc_gear) || sensor_fault(adc_motor)) {
        out.torque_x10 = 0;
        out.reason = "SENSOR";
        return out;
    }
    if (D0_T_START_C <= 0 || D0_T_LIMIT_C <= D0_T_START_C) {
        out.torque_x10 = 0;
        out.reason = "UNMEASURED";
        return out;
    }
    temp = temp_gear_c > temp_motor_c ? temp_gear_c : temp_motor_c;
    if (temp >= D0_T_LIMIT_C) {
        out.torque_x10 = 0;
        out.reason = "LIMIT";
        return out;
    }
    if (temp <= D0_T_START_C) {
        out.torque_x10 = D0_SCREEN_TORQUE_NM * 10;
        out.reason = "HOLD";
        return out;
    }
    span = D0_T_LIMIT_C - D0_T_START_C;
    out.torque_x10 = (int)((D0_SCREEN_TORQUE_NM * 10L * (D0_T_LIMIT_C - temp)) / span);
    out.reason = "DERATE";
    return out;
}

void d0_format(int torque_x10, const char *reason, char *line, int line_len) {
    int i = 0;
    const char *prefix = "D0 ";
    if (!line || line_len <= 0) return;
    line[0] = 0;
    if (!reason || !reason[0] || torque_x10 < 0 || torque_x10 > D0_SCREEN_TORQUE_NM * 10) return;
    while (*prefix && i < line_len - 1) {
        line[i++] = *prefix++;
    }
    while (*reason && i < line_len - 1) {
        line[i++] = *reason++;
    }
    if (i < line_len - 1) {
        line[i++] = ' ';
    }
    if (line_len - i < (torque_x10 >= 100 ? 5 : 4)) {
        line[0] = 0;
        return;
    }
    if (torque_x10 >= 100) line[i++] = (char)('0' + torque_x10 / 100);
    line[i++] = (char)('0' + (torque_x10 / 10) % 10);
    line[i++] = '.';
    line[i++] = (char)('0' + torque_x10 % 10);
    line[i] = 0;
}
