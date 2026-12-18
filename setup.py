import os
import shutil
from pathlib import Path

from setuptools import find_packages, setup
from setuptools.command.build_py import build_py


class BoardBuild(build_py):
    def run(self):
        # Identify the board.
        board = os.getenv('BOARD')
        if not board:
            board_file = Path('/proc/device-tree/chosen/pynq_board')
            if board_file.is_file():
                board = board_file.read_bytes().rstrip(b'\0\n').decode()

        if board not in ('RFSoC4x2', 'ZCU208', 'ZCU216'):
            raise ValueError(
                'Set BOARD to RFSoC4x2, ZCU208 or ZCU216 before building.'
            )

        # Check the required bitstreams and clock files.
        source = Path('boards') / board
        bitstreams = [
            source / f'rfsoc-mts-{design}/bitstream/mts-{design}.xsa'
            for design in ('bypass', 'mixers')
        ]
        clocks = [
            source / 'xrfclk' / name
            for name in ('LMK04828_500.0.txt', 'LMX2594_500.0.txt')
        ]
        missing = [str(path) for path in bitstreams + clocks if not path.is_file()]
        if missing:
            raise FileNotFoundError(
                'Required board files are missing: ' + ', '.join(missing)
            )

        # Clear board data from any previous build before copying this board's files.
        target = Path(self.build_lib)
        for directory in ('rfsoc_mts/notebooks', 'rfsoc_mts/bitstream', 'xrfclk'):
            shutil.rmtree(target / directory, ignore_errors=True)
        super().run()

        # Copy the notebooks and images.
        shutil.copytree(
            source / 'notebooks',
            target / 'rfsoc_mts/notebooks',
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns('.ipynb_checkpoints', '__pycache__'),
        )

        # Copy bitstreams into rfsoc_mts and clock files into xrfclk.
        for path in bitstreams + clocks:
            directory = 'xrfclk' if path in clocks else 'rfsoc_mts/bitstream'
            destination = target / directory / path.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)


setup(
    version='0.1.0',
    description='RFSoC multi-tile and digital feature synchronisation demonstrations.',
    author='Ryan Provan',
    author_email='ryan.provan@strath.ac.uk, rjprovan2001@gmail.com',
    license='BSD-3-Clause',
    url='https://github.com/strath-sdr/rfsoc_mts',
    packages=find_packages(include=['rfsoc_mts', 'rfsoc_mts.*']),
    entry_points={
        'pynq.notebooks': ['rfsoc_mts = rfsoc_mts.notebooks'],
        'pynq.overlays': ['rfsoc_mts = rfsoc_mts.bitstream'],
    },
    cmdclass={'build_py': BoardBuild},
)