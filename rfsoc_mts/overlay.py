__author__ = "Ryan Provan, Andrew Maclellan"
__organisation__ = "The Univeristy of Strathclyde"
__support__ = "https://github.com/strath-sdr/rfsoc_mts"

import pynq
from pynq import Overlay, PL
from .hierarchies import SignalPlayer, SignalCapture
from .mts import MultiTileSynchronisation
import xrfclk
import xrfdc
import numpy as np
import matplotlib.pyplot as plt
import os


class Overlay(Overlay):
    """
    This overlay demonstrates RFSoC Multi-Tile Synchronization (MTS), enabling
    latency alignment across multiple RF-ADC and RF-DAC tiles. It supports
    synchronization of the RF Data Converter (RFDC) blocks, including
    NCO-enabled operation, by implementing digital feature synchronization.
    This is a key aspect of MTS when the data converters are operating in
    non-bypass mode.
    """
    def __init__(self,
                 lmx_freq=500,
                 lmk_freq=500,
                 dac_mts_reftile=2,
                 adc_mts_reftile=2,
                 dac_mts_tiles=0b0101,
                 adc_mts_tiles=0b0101,
                 bitfile_name=None,
                 sync_on_init=False,
                 **kwargs):
        
        # -- Generate default bitfile name --
        if bitfile_name is None:
            bitfile_name = 'mts-mixers.xsa'

        this_dir = os.path.dirname(__file__)
        bitfile_path = os.path.join(this_dir, 'bitstream', bitfile_name)
        if os.path.isfile(bitfile_path):
            bitfile_name = bitfile_path

        # -- Load bitstream/xsa --
        PL.reset()
        super().__init__(bitfile_name, **kwargs)
        
        # -- Setup RF clks & RFDCs for Multi-Tile Synchronisation (MTS) --
        xrfclk.set_ref_clks(
            lmk_freq = lmk_freq,
            lmx_freq = lmx_freq
        )

        self.dac_reftile = self.rfdc.dac_tiles[dac_mts_reftile]
        self.adc_reftile = self.rfdc.adc_tiles[adc_mts_reftile]

        # -- Configure DAC/ADC PLLs for MTS --
        self.dac_reftile.DynamicPLLConfig(1, lmx_freq, self.dac_reftile.PLLConfig['SampleRate'] * 1e3)
        self.adc_reftile.DynamicPLLConfig(1, lmx_freq, self.adc_reftile.PLLConfig['SampleRate'] * 1e3)

        # -- MTS clk wizard soft reset --
        self.sysref_capture.clkwiz.mmio.write_reg(0x0000, 0x000A) # necessary else adc won't synch consistently

        self.mts = MultiTileSynchronisation(
            rfdc = self.rfdc,
            dac_tiles = dac_mts_tiles,
            adc_tiles = adc_mts_tiles,
            dac_reftile = dac_mts_reftile,
            adc_reftile = adc_mts_reftile,
            sync_on_init=sync_on_init
        )
        self.mixers = self.mts.dfs_en
        
        # -- Insert your functionality below! --

    def generate_sinusoid(self, frequency):
        """
        Generate a sinusoid; frequency is in Hz.
        """
        dac_block = self.dac_reftile.blocks[0]
        Fs = dac_block.BlockStatus['SamplingFreq'] * 1e9 / dac_block.InterpolationFactor
        N = self.signal_player.length // 2 if self.mixers else self.signal_player.length
        t = np.arange(N, dtype=np.float64) / Fs
        signal = (np.exp(1j*2*np.pi*frequency*t) if self.mixers
                  else np.sin(2*np.pi*frequency*t))
        return signal

    def generate_chirp(self, frequency_range, window=True):
        """
        Generate a chirp signal; frequency_range is in Hz.
        """
        dac_block = self.dac_reftile.blocks[0]
        Fs = dac_block.BlockStatus['SamplingFreq'] * 1e9 / dac_block.InterpolationFactor
        N = self.signal_player.length // 2 if self.mixers else self.signal_player.length
        t = np.arange(N, dtype=np.single) / Fs

        k = (frequency_range[1] - frequency_range[0]) / t[-1]
        phase = 2*np.pi*(frequency_range[0]*t + 0.5*k*(t**2))
        signal = np.exp(1j*phase) if self.mixers else np.cos(phase)
        return signal if window else signal * np.hanning(N)

    def configure_rfdcs(self, dac_freq, adc_freq, nyquist_zone=1):
        """
        Configure all MTS ADC/DAC tiles and their enabled blocks. This
        configuration demonstrates the misalignment when no MTS is used.
        """
        for t, tile_data in self.mts.dac_dict['Tiles'].items():
            tile = self.rfdc.dac_tiles[t]
            for b, datapath in tile_data['Blocks'].items():
                if not datapath['FineMixers']:
                    continue
                block = tile.blocks[b]
                block.NyquistZone = nyquist_zone
                block.MixerSettings['Freq'] = dac_freq
                block.UpdateEvent(xrfdc.EVENT_MIXER)
                tile.SetupFIFO(True)

        for t, tile_data in self.mts.adc_dict['Tiles'].items():
            tile = self.rfdc.adc_tiles[t]
            for b, datapath in tile_data['Blocks'].items():
                if not datapath['FineMixers']:
                    continue
                block = tile.blocks[b]
                block.NyquistZone = nyquist_zone
                block.MixerSettings['Freq'] = -adc_freq
                block.UpdateEvent(xrfdc.EVENT_MIXER)
                tile.SetupFIFO(True)
        
    def plot_adc(self, sample_matrix, window, title="Signal Comparison"):

        iq = self.adc_reftile.blocks[0].MixerSettings['MixerMode'] in (
            xrfdc.MIXER_MODE_R2C, xrfdc.MIXER_MODE_C2C)

        if not iq and np.any(sample_matrix.imag != 0):
            raise ValueError("Hardware suggests a complex signal was captured.")

        adc_names = [name.capitalize() for name in self.signal_capture.bram_hierarchies]

        signals = sample_matrix[:, 0:window]
        x = np.arange(signals.shape[1])

        fig, axes = plt.subplots(
            2 if iq else 1, 1, sharex=True,
            figsize=(12, 6 if iq else 4), squeeze=False
        )
        axes = axes[:, 0]

        # -- Real and imaginary parts --
        for ax, part, values in zip(axes, ('Real', 'Imag'), (signals.real, signals.imag)):
            for i, sig in enumerate(values):
                ax.plot(
                    x,
                    sig,
                    color=COLOURS[i % len(COLOURS)],
                    linestyle='-',
                    marker=MARKERS[i % len(MARKERS)],
                    markersize=4,
                    label=adc_names[i]
                )

            ax.set_title(f"{part} ({title})")
            ax.set_ylabel("Amplitude")
            ax.legend()
        axes[-1].set_xlabel("Sample Index")

        plt.tight_layout()
        plt.show()









COLOURS = ['tab:blue','tab:orange','tab:green','tab:red','tab:purple','tab:pink','tab:olive','tab:cyan']
MARKERS = ['o', 'x', 's', '^', 'd', '*', 'v', 'P']
