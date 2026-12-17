import pandas as pd
# import xlrd
#------- Environnement variables -------
simulationName = 'HWCompARMA'

#------- Execution variables -------
#clockAccuracy is expressed as (ppmRX - ppmTX) (ppm)
clockAccuracy = 80
#T_a interval for wich we compute the curves (ms)
TAs = [180000,600000,3600000] 
#rangeData is the abscisse of the computed dot for curves (kbytes)
# Number of samples per parameter
Ns1P = [70]
# Number of parameters
NP = [4,8,12,16,20,24,28,32]
rangeData = []
# ------------- > NO COMPRESSION
for idx,val in enumerate(NP):
	rangeData.append(NP[idx] * Ns1P[0] * 4 *pow(10,-3) * 3)

rData_No = [i *Ns1P[0] * 4 *pow(10,-3) for i in NP]

# ------------- > CS
# CR value
CR = 5
rData_CS = [i *Ns1P[0] * 4 *pow(10,-3)/CR for i in NP]
for idx,val in enumerate(NP):
	rangeData.append(NP[idx] * Ns1P[0]/CR * 4 *pow(10,-3) * 3)

# ------------- > ARMA
rData_SSI = [i * 4 *pow(10,-3) for i in NP]
for idx,val in enumerate(NP):
	rangeData.append(NP[idx] * 4 *pow(10,-3) * 3)

rangeData = [26.8]
#PDR is the AVERAGE packet delivery ratio
# ex: 80% of PDR means we compute the needed energy to transmit 5 packets 
# as the one to actually send 6 packets
PDR = 0.95

def initializingTechnos():
	""""
	Please uncomment the technologie you want to compare, 
	along with the HW you want to use for comparison
	"""
	technoList = []

	from BLE import BLE
	BLE2 = BLE('newPaper','5.0', clockDrift = clockAccuracy)
	technoList.append(BLE2)

	from fifteenDotFour import FifteenDotFour
	B154 = FifteenDotFour('newPaper', clockDrift = clockAccuracy)
	technoList.append(B154)
	
	from TSCH import TSCH
	oldTSCH = TSCH('newPaper', drift = clockAccuracy)
	technoList.append(oldTSCH)
	# TSCH = TSCH('newsmartMeshIP', drift = clockAccuracy)
	# technoList.append(TSCH)
	
	from PSM import PSM
	PSM11 = PSM('oldPaper','11', clockDrift = clockAccuracy)
	technoList.append(PSM11)
	
	#1MHz ah technologies
	from ah import ah10_1
	ahTenOne = ah10_1('oldPaper20Rx', CD = clockAccuracy)
	technoList.append(ahTenOne)
	
	#2MHz ah technologies
	from ah import ah8_2
	ahEightTwo = ah8_2('oldPaper100Rx', CD = clockAccuracy)
	technoList.append(ahEightTwo)

	from ah import ah9_16
	ahNineSixteen = ah9_16('oldPaper200Rx', CD = clockAccuracy)
	technoList.append(ahNineSixteen)
		
	from LoRa import LoRa
	LoRaEUMinLowDC = LoRa(0.1,'oldPaper',"EuMin")
	technoList.append(LoRaEUMinLowDC)
	# LoRaEUMinHighDC = LoRa(1,'oldPaper',"EuMin")			
	# technoList.append(LoRaEUMinHighDC)
	
	LoRaEUMaxLowDC = LoRa(0.1,'oldPaper',"EuMax")
	technoList.append(LoRaEUMaxLowDC)
	# LoRaEUMaxHighDC = LoRa(1,'oldPaper',"EuMax")
	# technoList.append(LoRaEUMaxHighDC)
	
	
	
	# from SIGFOX import SIGFOX
	# SIGFOXEUMinLowDC = SIGFOX(0.1,'oldPaper',"100bps")
	# technoList.append(SIGFOXEUMinLowDC)
	# SIGFOXEUMinHighDC = SIGFOX(1,'oldPaper',"100bps")			
	# technoList.append(SIGFOXEUMinHighDC)
	
	# SIGFOXEUMaxLowDC = SIGFOX(0.1,'oldPaper',"1000bps")
	# technoList.append(SIGFOXEUMaxLowDC)
	# SIGFOXEUMaxHighDC = SIGFOX(1,'oldPaper',"1000bps")
	# technoList.append(SIGFOXEUMaxHighDC)
	
	
	return technoList
		
if __name__ == "__main__" :
	print ("TA_VALUES " + "  ".join([str(ta) for ta in TAs]))
	print ("SA_VALUES " + "  ".join([str(sa) for sa in rangeData]))
	print ("NAME " + simulationName)
	
	# loc = ("../Parametric_Compression.xlsx")
	# wb = xlrd.open_workbook(loc)
	# sheet_names = wb.sheet_names()
	# Time_ARMA = wb.sheet_by_name('Time_ARMA')

	# exec_time = Time_ARMA.col_values(1)
	# for i in range(Time_ARMA.nrows):
	#	exec_time = exec_time.append(Time_ARMA.cell_value(i, 1))
	# print exec_time

		
