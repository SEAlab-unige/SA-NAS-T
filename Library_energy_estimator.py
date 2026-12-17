import numpy as np
import matplotlib.pyplot as plt

# ---> BLE 5.0
from iotFiles.BLE import BLE
# ---> LoRa Min/Max EU limitations
from iotFiles.LoRa import LoRa
# ---> 802.15.4 ! This is the protocol currently employed by the Tranceiver in the Sensor node used in previous papers
from iotFiles.fifteenDotFour import FifteenDotFour

def Select_TxProtocol(protocol,clock):
    if (protocol == 'BLE'):
        techno = BLE('nRF51822', '5.0', clockDrift=clock)
    elif (protocol == 'LoRaMin'):
        techno = LoRa(0.1, 'SX1272', "EuMin")
    elif (protocol == 'LoRaMax'):
        techno = LoRa(0.1, 'SX1272', "EuMax")
    elif (protocol == '802.15.4'):
        techno = FifteenDotFour('nRF52840', clockDrift=clock)
    else:
        techno = []
        print('Selected protocol is not consistent')
    return techno

def Compute_Payload(architecture, model_output, num_samples):
    if architecture == 'fully':
        payload = 8
    elif architecture == 'aggregator':
        payload = model_output*4*8
    else:
        # it is assumed that each sample is represented as a fp32 word of 4 bytes
        payload = num_samples*4*8
    return payload

def Plot_EnergyProbe(Time, Current, V_batt, ratio_periodH,Coeff,Tacq,Fs):
    colors = ['#4C5B5C', '#FF715B', '#F9CB40', '#BCED09', '#2F52E0']
    lab = "Coeff:" + str(Coeff) + "- T:" + str(Tacq) + " s" + "- Fs:" + str(Fs) + " Hz"
    states = ["Sleep", "Idle", "Acq", "Inf", "Tx"]
    En = np.array([Time.Tsleep * Current.Isleep, Time.Tidle * Current.Iidle, Time.Tacq * Current.Iacq, Time.Tinf * Current.Iinf, Time.Ttx * Current.Itx]) * V_batt * ratio_periodH / 1000

    fig, ax = plt.subplots()
    ax.bar(states, En, color=colors, width=0.4)
    ax.set_title(lab)
    ax.set_ylabel("log-Energy [J/h]")
    ax.set_yscale('log')
    plt.show()
    return

def Energy_Simulator(Coeff,Tacq,Fs,flops,protocol,architecture,model_output,verbose,detections_per_hour=1):
    # Energy Harvester introduced to extend battery life cycle
    EH = EnergyHarvester(type='solar', cell_eff=0.25, cell_surf=1316, cell_num=4, veh_power=0)

    N_state = 5  # Number of states of the board: SLEEP-IDLE-ACQUISITION-INFERENCE-TX
    clock = 16  # [MHz] MCU clock frequency

    # **********************************************
    # ************ CURRENT METER    ****************
    # **********************************************
    # Profiled current of the sensor node with STM32L496 MCU in [mA]
    Current = CurrentMeter(Isleep=0.059, Iidle=16.15, Iacq=16.60, Iinf=16.21, Itx=34.40)

    # **********************************************
    # ************ TIME ESTIMATION *****************
    # **********************************************
    # -----> Set daily duty-cycle
    SEC_H = 60 * 60  # [s/h]
    SEC_DAY = 24 * SEC_H  # [s/d].
    DAY_SESS = 24 * detections_per_hour  # daily monitoring sessions (once per hour).
    H_per_day = 24 / 24  # ratio between h and system activations
    DUTY_time = SEC_DAY * H_per_day / DAY_SESS  # [s] period of the duty-cycle
    ratio_periodH = SEC_H / DUTY_time  # ratio between seconds/h and period in active mode

    # -----> BATTERY AUTONOMY ESTIMATION
    V_batt = 4.15  # [V] refence voltage of the battery
    C_batt = 4.5   # [Ah] capacity of the battery
    E_batt = V_batt * C_batt * SEC_H  # [J] Energy stored in the Battery

    Tidle = 0#16.8  # [s] time spent in idle state (fixed quantity for the designed node)

    # -------------------------> Inference time estimation [s]
    if (clock == 80):
        Tinf = (flops + 23.815) / 80000 * pow(10,-3)
    elif (clock == 16):
        Tinf = (flops + 5.1541) / 16000 * pow(10, -3)


    Time = TimeMeter(Tsleep=DUTY_time, Tidle=Tidle, Tacq=Tacq, Tinf=Tinf, Ttx=0)

    # -------------------------> TX time estimation
    # Tx protocol selection
    techno = Select_TxProtocol(protocol,clock)

    # Network configuration
    #model_output = 330  # this is just a garbage value, that is activated in case the mode "aggregator" is selected
    payload = Compute_Payload(architecture, model_output, Tacq * Fs)

    Etx_tot = techno.energyConsumption(amountOfData=payload, time=SEC_H)
    Ttx = Etx_tot['timeTxMode'] + Etx_tot['timeRxMode']
    Time.Ttx = Ttx

    # Update the Sleep time once all the other time intervals are known
    Time.Tsleep = DUTY_time - Tacq - Time.Tinf - Time.Ttx - Tidle

    # **********************************************
    # ************ ENERGY ESTIMATION ***************
    # **********************************************

    Energy = (Time.Tsleep * Current.Isleep) + (Time.Tidle * Current.Iidle) + (Time.Tacq * Current.Iacq) + (
                Time.Tinf * Current.Iinf) + (Time.Ttx * Current.Itx)
    Energy_H = Energy * V_batt * ratio_periodH / 1000
    Energy_D = Energy_H * 24 * H_per_day
    Power_D = Energy_D / (24 * SEC_H)
    BATT_life_H = E_batt / (Power_D * SEC_H)
    BATT_life_D = BATT_life_H / 24
    Energy_1_det = + (Time.Tacq * Current.Iacq) + (Time.Tinf * Current.Iinf) + (Time.Ttx * Current.Itx)

    if (verbose):
        # print(techno)
        print("\n *----- Architecture/Tx -----*")
        print("\t Protocol : "+protocol +"\t Architecture type : "+architecture)
        print("*----- Sensing Configuration -----*")
        print("\t Coeff : " + str(Coeff) + "\t T : " + str(Tacq) + " s" + "\t Fs : " + str(Fs) + " Hz")
        print("*----- Estimated Energy/hour -----*")
        print("\t *** TOTAL : "+str(Energy_H)+" J")
        print("*----- Estimated Energy for one detection -----*")
        print("\t *** TOTAL : "+str(Energy_1_det)+" J")
        print("*----- Estimated Battery life : "+str(BATT_life_D)+" days"+" -----*")
        Plot_EnergyProbe(Time,Current,V_batt,ratio_periodH, Coeff,Tacq,Fs)

    return Energy_H, BATT_life_H


class EnergyHarvester:
  def __init__(self, type, cell_eff, cell_surf, cell_num, veh_power):
      self.type = type
      self.cell_eff = cell_eff   # Efficiency
      self.cell_surf = cell_surf # [mm2] effective area
      self.cell_num = cell_num   # cells
      self.veh_power = veh_power # [mW] supplied power by the solar EH

class CurrentMeter:
    def __init__(self, Isleep, Iidle, Iacq, Iinf, Itx):
        self.Isleep = Isleep
        self.Iidle = Iidle
        self.Iacq = Iacq
        self.Iinf = Iinf
        self.Itx = Itx

class TimeMeter:
    def __init__(self, Tsleep, Tidle, Tacq, Tinf, Ttx):
        self.Tsleep = Tsleep
        self.Tidle = Tidle
        self.Tacq = Tacq
        self.Tinf = Tinf
        self.Ttx = Ttx