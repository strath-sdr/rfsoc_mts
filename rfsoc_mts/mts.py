__author__ = "Ryan Provan"
__organisation__ = "The Univeristy of Strathclyde"
__support__ = "https://github.com/strath-sdr/rfsoc_mts"

import xrfdc
import os
from time import sleep

board = os.getenv('BOARD')


class MultiTileSynchronisation():
    
    def __init__(
        self,
        rfdc,
        dac_tiles=0b1111,
        adc_tiles=0b1111,
        dac_reftile=None,
        adc_reftile=None,
        nco_dac=1000,
        nco_adc=1000,
        DigitalFeatureSynch=False,
        sync_on_init=True
    ):
        """
        Configure and synchronise RFSoC RF-ADC and RF-DAC tiles using
        Multi-Tile Synchronisation (MTS). Optional digital feature
        synchronisation is supported for designs that employ digital fine
        mixers.

        Args:
            rfdc: PYNQ RFDC driver object.
            dac_tiles: Bitmask describing DAC tiles to synchronise.
            adc_tiles: Bitmask describing ADC tiles to synchronise.
            dac_reftile: MTS reference DAC tile; inferred from clock routing
                if None.
            adc_reftile: MTS reference ADC tile; inferred from clock routing
                if None.
            nco_dac: DAC NCO frequency in MHz.
            nco_adc: ADC NCO frequency in MHz.
            DigitalFeatureSynch: Enable Digital Feature Synchronisation.
            sync_on_init: Synchronise during initialisation.
        """

        # -- Init attributes --
        self.rfdc = rfdc
        self._nco_dac = nco_dac
        self._nco_adc = nco_adc

        # -- Configure MTS --
        self.configure_mts(dac_tiles, adc_tiles, dac_reftile, adc_reftile)
        self.dfs_en |= DigitalFeatureSynch
        
        # -- Synchronise on initilisation --
        if sync_on_init:
            self.mts_sync()
    
    @property
    def nco_adc(self):
        return self._nco_adc
    @nco_adc.setter
    def nco_adc(self, fc):
        self._sync_nco_adc(fc)
        
    @property
    def nco_dac(self):
        return self._nco_dac
    @nco_dac.setter
    def nco_dac(self, fc):
        self._sync_nco_dac(fc)

    def configure_mts(self, dac_tiles, adc_tiles, dac_reftile=None, adc_reftile=None):
        """Configures MTS for the specified DAC/ADC tiles and reference tiles.
        """
        # -- Discover RFDC tiles/blocks against bitmasks --
        self.dfs_en = False
        self.dac_dict = self._discover_rfdcs(self.rfdc.dac_tiles, dac_tiles)
        self.adc_dict = self._discover_rfdcs(self.rfdc.adc_tiles, adc_tiles)
        self.dac_tiles = sum(1 << tile for tile in self.dac_dict['Tiles']) # Removing disabled DAC tiles
        self.adc_tiles = sum(1 << tile for tile in self.adc_dict['Tiles']) # Removing disabled ADC tiles

        ## -- Initialise MTS config for DAC/ADC tiles --
        self.dac_reftile = self._discover_reftile(xrfdc.DAC_TILE) if dac_reftile is None else dac_reftile
        self.adc_reftile = self._discover_reftile(xrfdc.ADC_TILE) if adc_reftile is None else adc_reftile
        self.dac_config = self.rfdc.MultiConverter_Init(RefTile=self.dac_reftile)
        self.dac_config['Tiles'] = self.dac_tiles
        self.adc_config = self.rfdc.MultiConverter_Init(RefTile=self.adc_reftile)
        self.adc_config['Tiles'] = self.adc_tiles

        self.rfdc.MTS_Sysref_Config(self.dac_config, self.adc_config,
                                    xrfdc.MTS_SYSREF_ENABLE) # Ensure SYSREF capture is enabled
    
    def mts_sync(self, DacTargetLatency=-1, AdcTargetLatency=-1):
        """Synchronises gearbox FIFOs and digital features (if required) for
        active tiles/blocks.
        """
        self.dac_config['Target_Latency'] = DacTargetLatency
        self.adc_config['Target_Latency'] = AdcTargetLatency

        # -- Synchronise Gearbox FIFOs --
        self.dac_config = self.rfdc.MultiConverter_Sync(xrfdc.DAC_TILE, self.dac_config)
        self.adc_config = self.rfdc.MultiConverter_Sync(xrfdc.ADC_TILE, self.adc_config)
        
        # -- Disable SYSREF capture (no longer necessary) --
        sleep(0.1)
        self.rfdc.MTS_Sysref_Config(self.dac_config, self.adc_config, xrfdc.MTS_SYSREF_DISABLE)

        # -- Synchronise digital features --
        if self.dfs_en:
            # TODO: Read NCO frequencies from selected tiles; the clock reference may be outside these dictionaries.
            dac_block = next(iter(self.dac_dict['Tiles'][self.dac_reftile]['Blocks']))
            adc_block = next(iter(self.adc_dict['Tiles'][self.adc_reftile]['Blocks']))
            self.nco_dac = self.rfdc.dac_tiles[self.dac_reftile].blocks[dac_block].MixerSettings['Freq']
            self.nco_adc = -self.rfdc.adc_tiles[self.adc_reftile].blocks[adc_block].MixerSettings['Freq']
            
                      
    def report_mts(self):
        """Reports MTS results for all enabled RFDCs.
        """
        reports = [
            ("DAC", self.dac_config, self.dac_dict),
            ("ADC", self.adc_config, self.adc_dict),
        ]

        for name, config, converter_dict in reports:
            for n in converter_dict['Tiles']:
                print(f"--- {name} Tile {n} report ---")
                print(f"  Latency:\t{config['Latency'][n]}")
                print(f"  Offset:\t{config['Offset'][n]}")
                print(f"  DTC Code:\t{config['DTC_Set_T1']['DTC_Code'][n]}")
                print(f"  Num Windows:\t{config['DTC_Set_T1']['Num_Windows'][n]}")
                print(f"  Max Gap:\t{config['DTC_Set_T1']['Max_Gap'][n]}")
                print(f"  Min Gap:\t{config['DTC_Set_T1']['Min_Gap'][n]}")
                print(f"  Max Overlap:\t{config['DTC_Set_T1']['Max_Overlap'][n]}\n")

                
    def _sync_nco_dac(self, freq, nyquist_zone=1):
        """Sets/resets enabled RF-DAC NCO frequency/phase on the SYSREF trigger.
        """
        self.rfdc.MTS_Sysref_Config(self.dac_config, self.adc_config, xrfdc.MTS_SYSREF_DISABLE) # Ensure SYSREF capture is disabled
        
        # -- Set DAC NCO frequency --
        for t, tile_data in self.dac_dict['Tiles'].items():
            tile = self.rfdc.dac_tiles[t]
            for b, datapath in tile_data['Blocks'].items():
                if datapath['FineMixers']:
                    block = tile.blocks[b]
                    block.NyquistZone = nyquist_zone
                    block.MixerSettings['EventSource'] = xrfdc.EVNT_SRC_SYSREF
                    block.MixerSettings['Freq'] = freq
                    block.ResetNCOPhase()
        self._nco_dac = freq
        self._trigger_sysref() # Invoke a rising edge on the sysref signal
            
    def _sync_nco_adc(self, freq, nyquist_zone=1):
        """Sets/resets enabled RF-ADC NCO frequency/phase on the SYSREF trigger.
        """
        self.rfdc.MTS_Sysref_Config(self.dac_config, self.adc_config, xrfdc.MTS_SYSREF_DISABLE) # Ensure SYSREF capture is disabled
        
        # -- Set ADC NCO frequency --
        for t, tile_data in self.adc_dict['Tiles'].items():
            tile = self.rfdc.adc_tiles[t]
            for b, datapath in tile_data['Blocks'].items():
                if datapath['FineMixers']:
                    block = tile.blocks[b]
                    block.NyquistZone = nyquist_zone
                    block.MixerSettings['EventSource'] = xrfdc.EVNT_SRC_SYSREF
                    block.MixerSettings['Freq'] = -freq
                    block.ResetNCOPhase()
        self._nco_adc = freq
        self._trigger_sysref() # Invoke a rising edge on the sysref signal
        
    def _trigger_sysref(self):
        """Briefly toggles SYSREF capture to invoke a rising edge
        """
        self.rfdc.MTS_Sysref_Config(self.dac_config, self.adc_config, xrfdc.MTS_SYSREF_ENABLE)
        sleep(0.1)
        self.rfdc.MTS_Sysref_Config(self.dac_config, self.adc_config, xrfdc.MTS_SYSREF_DISABLE)

    def _discover_reftile(self, converter_type):
        """Infer the MTS reference tile from the active tiles' clock routing.
        """
        converter_dict = self.dac_dict if converter_type == xrfdc.DAC_TILE else self.adc_dict
        tiles = converter_dict['Tiles'].keys()
        if not tiles:
            return 0

        # -- Discover clock distributions for the active tiles --
        tile_sources = {}
        clock_forwarding = False
        for dist in self.rfdc.ClkDistribution['Distributions']:
            if dist['SourceTileId'] == 0xFF:
                continue
            for tile in tiles:
                if dist['SampleRates'][converter_type][tile] > 0:
                    tile_sources[tile] = (dist['SourceType'], dist['SourceTileId'])
                    if dist['DistributedClock'] != 0:
                        clock_forwarding = True

        # Every selected tile must have a known clock source.
        if len(tile_sources) != len(tiles):
            raise ValueError("Clock routing could not be determined for all selected tiles.")

        # Independent clocks use reference tile 0.
        if not clock_forwarding:
            return 0

        # Forwarded clocks must share one source across all selected tiles.
        sources = set(tile_sources.values())
        if len(sources) != 1:
            raise ValueError("Selected tiles use multiple clock distributions; specify an MTS reference tile.")

        source_type, source_tile = sources.pop()
        if source_type != converter_type:
            raise ValueError("Clock supplied by another converter type; specify an MTS reference tile.")

        return source_tile

    def _discover_rfdcs(self, converter, mask):
        """Find converter tiles/blocks within the mask which areenabled and
        configured for MTS.
        """
        converter_dict = {}

        # -- Discover DAC/ADC tiles --
        for tile, driver in enumerate(converter):
            if not (mask & (1 << tile)) or driver.CheckTileEnabled() != 0 or not driver.MTSEnable:
                continue
            blocks = {}
            for block in range(4):
                if driver.blocks[block].CheckBlockEnabled() != 0:
                    continue
                fine_mixers = driver.blocks[block].MixerSettings['MixerType'] == xrfdc.MIXER_TYPE_FINE
                blocks[block] = {'FineMixers': fine_mixers}
                if fine_mixers:
                    self.dfs_en = True
            if blocks:
                converter_dict[tile] = {'Blocks': blocks}

        return {'Tiles': converter_dict}
