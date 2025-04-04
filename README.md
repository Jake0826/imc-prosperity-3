# IMC Prosperity 3 Competition Setup

## Open Source Tools

https://github.com/jmerle/imc-prosperity-3-backtester
https://github.com/ericcccsliu/imc-prosperity-2

## Running the Backtester

Stay in the main directory then run 

python backtester/runner.py

I want to note that make sure to check out runner.py and make the following updates:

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

TODO: speed up the lag in the visulizer when checking specific timestamps. also make sure i am handling when i take market trades correctly in backtesters. i think i have to change this method so it still shows the original trades. (before i interacted with them, opposed to whats remaining)