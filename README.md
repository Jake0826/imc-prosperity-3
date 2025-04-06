# IMC Prosperity 3 Competition Setup

## Open Source Tools

https://github.com/jmerle/imc-prosperity-3-backtester
https://github.com/ericcccsliu/imc-prosperity-2

Prosperity 1:
2nd place: https://github.com/ShubhamAnandJain/IMC-Prosperity-2023-Stanford-Cardinal
57th place: https://github.com/MichalOkon/imc_prosperity
91st place: https://github.com/nicolassinott/IMC_Prosperity

Prosperity 2:
2nd place: https://github.com/ericcccsliu/imc-prosperity-2
9th place: https://github.com/jmerle/imc-prosperity-2
13th place: https://github.com/pe049395/IMC-Prosperity-2024
124th place: https://github.com/cpartridge18/prosperity-24
368th place: https://github.com/AcreixYuan/IMC-Prosperity-2
381st place: https://github.com/davidteather/imc-prosperity-2024


## Running the Backtester

Stay in the main directory then run 

python backtester/runner.py

I want to note that make sure to check out backtest_config.py and make the following updates:

Make sure 

    from algorithmic_trading.tutorial.Trader import Trader


is the correct trader file 

Make sure file_paths lead to the correct files


Note that the output is sent to the logger 

# Generate a filename with the current timestamp
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
log_filename = f"{timestamp}.log"

in the logs dir instde backtester

## Visualization

make sure to pip install requirements then run (if you get an issue with dependcies it still might run so still try to run it)
 streamlit run visualizer/app2.py  and upload the backtest file from logs di of backtester

## Known Issues / TODOs

TODO: speed up the lag in the visulizer when checking specific timestamps. 