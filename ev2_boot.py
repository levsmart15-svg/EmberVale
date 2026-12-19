# Ember Vale 2.1 Lite / LAFVIN ESP32-S3 / ST7789 / ES8311
import gc
import micropython
gc.collect()
print("Lite | free before frame:",gc.mem_free())
frame = bytearray(38400)
import st7789py as st
gc.collect()
print("Lite | free after display driver:",gc.mem_free())
