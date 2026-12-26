"""Upload adapter. Final strings and their exact release times are not known yet."""
from bisect import bisect_left
from math import gcd

import numpy as np
from scipy.signal import resample_poly

from .ornaments import _key, _motion, analyze_ornaments, RATE, Spectrum


def for_chart(audio, rate, notes, controls):
    played=sorted((t,m,controls.get(_key(t,m),[d])[0]) for t,m,d in notes)
    hints=analyze_ornaments(audio,rate,played)
    # When string assignment shortens an overlapping note to the next
    # attack, the offline analysis sees a zero gap. Test that possibility
    # here. The arranger must still confirm immediate reuse of that string.
    times=[t for t,m,d in played]
    an=None
    for j,(t,m,d) in enumerate(played):
        if not j or t<.14 or d<.105 or t-times[j-1]<.065:continue
        if j+1<len(times) and times[j+1]-t<.055:continue
        for a,p,hold in played[bisect_left(times,t-.96):j]:
            if not (1<=abs(m-p)<=5 and t-a>.115 and a+hold>t+.065):continue
            if an is None:
                g=gcd(rate,RATE)
                x=resample_poly(np.asarray(audio,dtype='f'),RATE//g,rate//g)
                an=Spectrum(x/max(1e-6,np.max(abs(x))))
            move=_motion(an,t,440*2**((p-69)/12),440*2**((m-69)/12))
            if move:hints[_key(a,p)+'/'+_key(t,m)]=move
    return hints
