<img src="strathsdr_nw_banner.png" width="100%">

<table border="0" align="center">
    <tr border="0">
        <td align="center" width="50%" border="0">
            <img src="https://www.rfsocbook.com/wp-content/uploads/2022/12/RFSoC3D_v4-1433x1536.png" alt="oscthumb" style="width: 60%" border="0"/>
        </td>
        <td align="center" width="50%" border="0">
            <font size=7><b>Available Now!</b></font size> <br> <font size=5>Software Defined Radio with Zynq® UltraScale+ RFSoC</font size> <br> <font size=4><a href="https://rfsocbook.com/">Free Download</a> <br><a href="https://www.amazon.com/Software-Defined-Radio-Ultrascale-RFSoC/dp/1739588606?keywords=zynq+rfsoc&qid=1673452844&sprefix=%2Caps%2C137&sr=8-1&linkCode=ll1&tag=thzybo-20&linkId=0bf245a543fd4af4625086df4c190928&language=en_US&ref_=as_li_ss_tl">Printed Edition</a></font size>
        </td>
    </tr>
</table>

# PYNQ Multi-Tile Sychronisation on RFSoC.
This repository provides a set of Vivado reference designs and Jupyter Notebooks to demonstrate the syncrhonisation of Radio Frequency Data Converters (RFDCs) on the RFSoC device using the Multi-Tile Synchronisation engine using the PYNQ framework. The repository demonstrates designs targetted for systems whose RFDCs are configured to operate both (1) with digital mixing stages (Digital Feature Synchronisation), and without digital mixing stages (Bypass Mode). Adoption of the Fine Mixers requires extra syncrhonisation stages to achieve phase alignment between data converters.

This repository has been tested with [PYNQ image v4.1](https://github.com/Xilinx/PYNQ/releases) (Vivado 2025.2) for the following RFSoC development boards. Newer PYNQ versions may require different Vivado versions; please verify compatibility against the PYNQ release notes:

| Board | Converter rate |
| --- | --- |
| [RFSoC4x2](http://rfsoc-pynq.io/) | 4 GS/s |
| [ZCU208](https://www.amd.com/en/products/adaptive-socs-and-fpgas/evaluation-boards/zcu208.html) | 4 GS/s |
| [ZCU216](https://www.amd.com/en/products/adaptive-socs-and-fpgas/evaluation-boards/zcu216.html) | 2 GS/s |

<p align="center">
  <img src="./demonstration.gif" width="75%" height="75%" />
</p>

## Quick Start
Follow the instructions below to install the Multi-Tile Synchronisation (MTS) Demonstrator. <b>You will need to give your board access to the internet</b>.
*  Power on your RFSoC development board with an SD Card containing a fresh PYNQ v4.1 image or greater.
*  Navigate to Jupyter Labs by opening a browser (preferably Chrome) and connecting to `http://<board_ip_address>:9090/lab`.
* We need to open a terminal in Jupyter Lab. Firstly, open a launcher window as shown in the figure below:

<p align="center">
  <img src="./open_jupyter_launcher.jpg" width="50%" height="50%" />
</p>

* Now open a terminal in Jupyter as illustrated below:

<p align="center">
  <img src="./open_terminal_window.jpg" width="50%" height="50%" />
</p>

Run the command below in the Jupyter terminal to install the MTS demonstrator for a classic PYNQ image:

```sh
pynq install git+https://github.com/strath-sdr/rfsoc_mts
```

or the following command for a PYNQ.remote image:

```sh
pynq install git+https://github.com/strath-sdr/rfsoc_mts --board <BOARD> #e.g. BOARD=RFSoC4x2
```

Once installation is complete, you will find the notebooks and images in the Jupyter workspace directory, in a folder named `rfsoc_mts`.

## Using the Project Files
The following software is required to use the project files in this repository.
- Vivado Design Suite 2025.2

### Vivado
This project can be built with Vivado from the command line. Open Vivado 2025.2 and execute the following commands into the tcl console:
```sh
cd /<repository-location>/boards/<board-name>/rfsoc-mts-bypass/
```
Use `rfsoc-mts-mixers/` instead for the fine mixer design. Run `make block_design` to create only the Vivado project, or build the project and bitstream with:
```sh
make all
```

Alternatively, run the entire project build:
```sh
make all
```

## Acknowledgements
This work was inspired by AMD's open-source [RFSoC-MTS](https://github.com/Xilinx/RFSoC-MTS/) project.

## License 
[BSD 3-Clause](../../blob/master/LICENSE)
 
