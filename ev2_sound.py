from ev2_compat import micropython, ptr32
SFX_RATE = 16000
SFX_VOLUME = 0xA7  # ES8311, -12 dB. 0x9B is another 6 dB quieter.
CUES = (
    (),
    ((74,1050,190,4700,66),),                            # blade
    ((76,580,115,4000,84),),                             # dash
    ((94,310,820,5200,0),),                              # jump
    ((35,620,880,4500,0),(70,890,1319,4600,0)),          # extra jump
    ((22,1050,550,6600,40),(54,300,118,6400,22)),        # hit
    ((26,1680,1530,5500,14),(74,1180,1170,4200,0)),      # parry
    ((40,520,220,5800,18),(82,300,75,5700,24)),          # enemy down
    ((52,988,988,5000,0),(92,1480,1480,4400,0)),         # star
    ((52,390,150,6500,23),(90,258,94,5900,12)),          # hurt
    ((58,494,494,4800,0),(62,740,740,4800,0),
     (98,988,988,4400,0)),                               # shrine / secret
    ((54,440,440,4600,0),(54,523,523,4600,0),
     (54,659,659,4600,0),(115,880,880,4400,0)),          # theme
)


# 32-bit stereo BCLK. Refill only after the I2S callback releases the buffer.
@micropython.viper
def sound_block(buffer, note):
    dst = ptr32(buffer)
    n = int(len(buffer)) >> 3
    if n < 2:
        return
    f = int(note[1])
    target = int(note[2])
    peak = int(note[3])
    mix = int(note[4])
    inc = (f << 20) // 16000
    step = ((target - f) << 20) // (16000 * n)
    phase = 0
    noise = 19
    i = 0
    while i < n:
        x = (phase >> 11) & 511
        if x > 255:
            x = 511 - x
        noise = (251 * noise + 173) & 65535
        x = (x - 128) * (100 - mix) + ((noise >> 8) - 128) * mix
        amp = (peak * (n - 1 - i)) // n
        if i < 64:
            amp = (amp * i) >> 6
        sample = ((x * amp) >> 14) << 16
        dst[i * 2] = sample
        dst[i * 2 + 1] = sample
        phase = (phase + inc) & 1048575
        inc += step
        i += 1
