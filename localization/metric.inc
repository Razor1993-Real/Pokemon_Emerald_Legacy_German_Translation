static void PrintMetric(u16 value, const u8 *unit, u8 left, u8 top)
{
    u8 buffer[10];
    ConvertIntToDecimalStringN(buffer, value / 10, STR_CONV_MODE_RIGHT_ALIGN, 3);
    buffer[3] = CHAR_COMMA;
    buffer[4] = CHAR_0 + value % 10;
    StringCopy(buffer + 5, unit);
    PrintInfoScreenText(buffer, left, top);
}

static void PrintMonHeight(u16 height, u8 left, u8 top)
{
    static const u8 meters[] = _(" m");
    PrintMetric(height, meters, left, top);
}

static void PrintMonWeight(u16 weight, u8 left, u8 top)
{
    static const u8 kilograms[] = _(" kg");
    PrintMetric(weight, kilograms, left, top);
}
