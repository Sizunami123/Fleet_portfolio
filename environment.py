import numpy as np
import pandas as pd
import math
from paths import parameter_file
from portfolio import normalize_portfolio
from gfs_policy import (
    GFS_BASELINE,
    gfs_freeze_start_year,
    gfs_scenario_for_year,
    gfs_targets,
    scenario_reduction_rates_for_year,
)

csvInputIndices = pd.read_csv(filepath_or_buffer=parameter_file("index.csv"), encoding="utf_8", sep=",", index_col=0)
csvInputConst = pd.read_csv(filepath_or_buffer=parameter_file("constant.csv"), encoding="utf_8", sep=",", index_col=0)
index = csvInputIndices["Index"].to_dict()
const = csvInputConst["Value"].to_dict()
costVesselList = pd.read_csv(filepath_or_buffer=parameter_file("costVesselList.csv"), encoding="utf_8", sep=",", index_col=0).values.astype(float)
tank = pd.read_csv(filepath_or_buffer=parameter_file("tank.csv"), encoding="utf_8", sep=",", index_col=0).values.T[0].astype(float)
co2Vessel = pd.read_csv(filepath_or_buffer=parameter_file("co2Vessel.csv"), encoding="utf_8", sep=",", index_col=0).values.T[0].astype(float)
co2Aux = pd.read_csv(filepath_or_buffer=parameter_file("co2Aux.csv"), encoding="utf_8", sep=",", index_col=0).values.T[0].astype(float)
sizesOrder = pd.read_csv(filepath_or_buffer=parameter_file("sizesOrder2.csv"), encoding="utf_8", sep=",").values.T[0].astype(float)
gfsReqList = pd.read_csv(filepath_or_buffer=parameter_file("gfsReq1.csv"), encoding="utf_8", sep=",", index_col=0).values.astype(float)
gfsAttList = pd.read_csv(filepath_or_buffer=parameter_file("gfsAtt.csv"), encoding="utf_8", sep=",", index_col=0).values.astype(float)
eqlhv = pd.read_csv(filepath_or_buffer=parameter_file("eqlhv.csv"), encoding="utf_8", sep=",", index_col=0).values.T[0].astype(float)
rateVlsfoMin = pd.read_csv(filepath_or_buffer=parameter_file("rateVlsfoMin.csv"), encoding="utf_8", sep=",", index_col=0).values.T[0].astype(float)

class Market:
    def __init__(self, yearInitial, yearCurrent, yearFinal, shippingCompany, seed):
        self.name = 0
        self.yearInitial = yearInitial
        self.yearCurrent = yearCurrent
        self.yearFinal = yearFinal
        supplyInitial = shippingCompany.data.supply/const["rateShare"]
        self.demandInitial = supplyInitial*const["rateOccupancy"]
        self.supply = supplyInitial
        self.demand = self.demandInitial
        self.rateFreight = 0.0
        self.priceFuel = 0.0
        self.rng = np.random.default_rng(seed)
        self.dt = 1.0/(yearFinal-yearInitial+1)
        self.gfsAtt = 0.0

    def operateInitialFn(self, year):
        self.yearCurrent = year
        self.demand = self.demandFn(self.yearCurrent)
        self.rateFreight = self.rateFreightFn()
        self.priceFuel = self.priceFuelFn()
        self.gfsAtt = self.gfsAttFn(year)

    def operateFinalFn(self):
        self.supply = self.demand/const["rateOccupancy"]

    def supplyFn(self):
        supply = self.demand/const["rateOccupancy"]
        return supply
    
    def demandFn(self, yearCurrent):
        demand = self.demandInitial*(const["rateGrowth"]-1)/(self.yearFinal-(self.yearInitial-1))*(yearCurrent-(self.yearInitial-1))+self.demandInitial
        return demand
    
    def rateFreightFn(self):
        if self.yearCurrent == self.yearInitial:
            rateFreight = const["rateFreightInitial"]
        else:
            dW = self.rng.normal(0, np.sqrt(self.dt))
            rateFreightPrev = self.rateFreight
            rateFreight = rateFreightPrev+const["thetaRateFreight"]*(const["muRateFreight"]-rateFreightPrev)*self.dt+dW*const["sigmaRateFreight"]
            rateFreight = max([0, rateFreight])
        return rateFreight
    
    def priceFuelFn(self):
        if self.yearCurrent == self.yearInitial:
            priceFuel = np.array([const["priceVlsfoInitial"], const["priceLngInitial"], const["priceMethanolInitial"], const["priceAmmoniaInitial"], const["priceHydrogenInitial"]]).astype(float)
        else:
            priceVlsfo = self.priceVlsfoFn()
            priceLng = self.priceLngFn()
            priceMethanol = self.priceMethanolFn()
            priceAmmonia = self.priceAmmoniaFn()
            priceHydrogen = self.priceHydrogenFn()
            priceFuel = np.array([priceVlsfo, priceLng, priceMethanol, priceAmmonia, priceHydrogen]).astype(float)
        return priceFuel

    def priceVlsfoFn(self):
        dW = self.rng.normal(0, np.sqrt(self.dt))
        priceVlsfoPrev = self.priceFuel[0]
        priceVlsfo = priceVlsfoPrev+const["thetaVlsfo"]*(const["muVlsfo"]-priceVlsfoPrev)*self.dt+const["sigmaVlsfo"]*dW
        priceVlsfo = max([0, priceVlsfo])
        return priceVlsfo
    
    def priceLngFn(self):
        dW = self.rng.normal(0, np.sqrt(self.dt))
        priceLngPrev = self.priceFuel[1]
        priceLng = priceLngPrev+const["thetaLng"]*(const["muLng"]-priceLngPrev)*self.dt+const["sigmaLng"]*dW
        priceLng = max([0, priceLng])
        return priceLng
    
    def priceMethanolFn(self):
        dW = self.rng.normal(0, np.sqrt(self.dt))
        priceMethanolPrev = self.priceFuel[2]
        priceMethanol = priceMethanolPrev+const["thetaMethanol"]*(const["muMethanol"]-priceMethanolPrev)*self.dt+const["sigmaMethanol"]*dW
        priceMethanol = max([0, priceMethanol])
        return priceMethanol
    
    def priceAmmoniaFn(self):
        dW = self.rng.normal(0, np.sqrt(self.dt))
        priceAmmoniaPrev = self.priceFuel[3]
        priceAmmonia = priceAmmoniaPrev+const["thetaAmmonia"]*(const["muAmmonia"]-priceAmmoniaPrev)*self.dt+const["sigmaAmmonia"]*dW
        priceAmmonia = max([0, priceAmmonia])
        return priceAmmonia

    def priceHydrogenFn(self):
        priceH2 = self.priceFuel[4]
        return priceH2
    
    def gfsAttFn(self, year):
        gfsAtt = np.array(gfsAttList[int(year)-2000][1: 6]).astype(float)
        return gfsAtt

class ShippingCompany:
    def __init__(self, vesselInitial, yearInitial, yearCurrent, portfolioAll, regulator):
        self.name = 0
        self.portfolioAll = normalize_portfolio(portfolioAll)
        self.portfolio = 0
        self.portfolioTotalFn()
        self.vesselList = self.vesselListFn(vesselInitial)
        self.activateVesselTotalFn(yearInitial, yearCurrent, regulator)
        self.data = Data()
        self.supplyTotalFn()
        self.indexSize = 0

    def makeDecisionFn(self, market, regulator, database):
        self.activateVesselTotalFn(market.yearInitial, market.yearCurrent, regulator)
        self.optimizeRateVlsfoTotalFn(market, regulator)
        self.MaximizeSpeedTotalFn(market, regulator)
        self.retroFitTotalFn(market)
        self.orderVesselFn(market, regulator)
        dataTotal = self.dataTotalFn(market, regulator)
        database[market.yearCurrent-market.yearInitial] = dataTotal
        return database

    def vesselListFn(self, vesselInitial):
        vesselList = []
        for vessel in vesselInitial:
            vesselList.append(Vessel(vessel[0], vessel[1], vessel[2], vessel[3], vessel[4], vessel[5], vessel[6]))
        return vesselList

    def activateVesselTotalFn(self, yearInitial, yearCurrent, regulator):
        for vessel in self.vesselList:
            vessel.activateVesselFn(yearInitial, yearCurrent, regulator)

    def supplyTotalFn(self):
        supplyTotal = 0
        for vessel in self.vesselList:
            if vessel.availability <= 1:
                supply = vessel.supplyFn()
                vessel.data.supply = supply
                if vessel.availability == 1:
                    supplyTotal += supply
        self.data.supply = supplyTotal
    
    def optimizeRateVlsfoTotalFn(self, market, regulator):
        for vessel in self.vesselList:
            if vessel.availability == 1:
                if vessel.fuelType >= 1:
                    if vessel.fuelType == 3 and market.yearCurrent < const["yearAmmonia"]:
                        vessel.rateVlsfo = 1.0
                        print("Ammonia not available")
                    else:
                        vessel.rateVlsfo = vessel.optimizeRateVlsfoFn(market, regulator)
                else:
                    vessel.rateVlsfo = 0.0
                vessel.rateFuelType = 1.0-vessel.rateVlsfo
    
    def MaximizeSpeedTotalFn(self, market, regulator):
        for vessel in self.vesselList:
            if vessel.availability == 1:
                vessel.speed = vessel.speedMaxFn(market.yearCurrent, regulator)

    def retroFitTotalFn(self, market):
        for vessel in self.vesselList:
            if vessel.availability == 1:
                if vessel.ready >= 1:
                    if (vessel.yearDelivered+const["yearRetrofit"] == market.yearCurrent) or (vessel.yearDelivered+const["yearRetrofit"]*2 == market.yearCurrent):
                        vessel.retroFitFn(market)
    
    def portfolioTotalFn(self):
        self.portfolio = self.portfolioAll[0]
        self.portfolioAll = np.roll(self.portfolioAll, shift=-1, axis=0)

    '''
    # Workshop
    def portfolioTotalFn(self, portfolioNew):
        if " " in portfolioNew:
            portfolioNew = portfolioNew.split(" ")
        else:
            portfolioNew = list(portfolioNew)
        portfolioNew = np.array(portfolioNew).astype(float)
        self.portfolio = portfolioNew/10.0
    '''
        
    # Revise size of new vessels later
    def orderVesselFn(self, market, regulator):
        supplyDying = 0
        supplyDelivered = 0
        for vessel in self.vesselList:
            if vessel.availability == 1:
                if vessel.yearDelivered+const["yearVesselLife"]-const["yearVesselBuild"] == market.yearCurrent:
                    supplyDying += vessel.data.supply
            elif vessel.availability == 0:
                if vessel.yearDelivered == market.yearCurrent+const["yearVesselBuild"]:
                    supplyDelivered += vessel.data.supply
        demandFuture = market.demandFn(market.yearCurrent+const["yearVesselBuild"])
        supplyGap = max([0, demandFuture/const["rateOccupancy"]*const["rateShare"]-self.data.supply])
        supplyOrderTotal = supplyDying+supplyGap-supplyDelivered
        supplyOrder = self.portfolio*supplyOrderTotal
        fuelType = 0
        ready = 0
        for supplyOrderFuel in supplyOrder:
            while supplyOrderFuel > 0:
                size = sizesOrder[self.indexSize%len(sizesOrder)]
                vesselNew = Vessel(market.yearCurrent+const["yearVesselBuild"], fuelType, 0.0, ready, size, 0, 0)
                vesselNew.speed = vesselNew.speedMaxFn(market.yearCurrent+const["yearVesselBuild"], regulator)
                self.vesselList.append(vesselNew)
                supplyNew = vesselNew.supplyFn()
                supplyOrderFuel -= supplyNew
                self.indexSize += 1
            if fuelType >= 2:
                fuelType += 1
                ready = 0
            else:
                if ready == 3:
                    fuelType += 1
                    ready = 0
                else:
                    if fuelType == 0:
                        ready += 1
                    elif fuelType == 1:
                        if ready == 0:
                            ready = 2
                        elif ready == 2:
                            ready = 3

    def dataTotalFn(self, market, regulator):
        supplyTotal = 0
        ghgTotal = 0
        salesTotal = 0
        costFuelTotal = 0
        costVesselTotal = 0
        costVariableTotal = 0
        costOtherTotal = 0
        costTotalTotal = 0
        fuelTotal = np.zeros(5).astype(float)
        rebateTotal = 0
        fee1Total = 0
        fee2Total = 0
        numVesselTotal = np.zeros(5).astype(float)
        numVesselNewTotal = np.zeros(5).astype(float)
        for vessel in self.vesselList:
            if vessel.availability == 1:
                supply = vessel.supplyFn()
                supplyTotal += supply
                vessel.data.supply = supply
                ghg = vessel.ghgFn(market.gfsAtt)
                ghgTotal += ghg
                vessel.data.ghg = ghg
                sales = vessel.salesFn(market.rateFreight)
                salesTotal += sales
                vessel.data.sales = sales
                costFuel = vessel.costFuelFn(market.priceFuel)
                costFuelTotal += costFuel
                vessel.data.costFuel = costFuel
                costVesselCapexTemp, costVesselOpex = vessel.costVesselFn()
                if (vessel.yearDelivered <= market.yearCurrent) and (vessel.yearDelivered+const["yearVesselLoan"] > market.yearCurrent):
                    costVesselCapex = costVesselCapexTemp
                else:
                    costVesselCapex = 0
                costVessel = costVesselCapex+costVesselOpex
                costVesselTotal += costVessel
                vessel.data.costVessel = costVessel
                costVariable = vessel.costVariableFn()
                costVariableTotal += costVariable
                vessel.data.costVariable = costVariable
                costOther = vessel.costOtherFn()
                costOtherTotal += costOther
                vessel.data.costOther = costOther
                costTotal = costFuel+costVessel+costVariable+costOther
                costTotalTotal += costTotal
                vessel.data.costTotal = costTotal
                fuelVessel, fuelAux = vessel.fuelFn()
                fuelVlsfo = eqlhv[0]*(fuelVessel+fuelAux)*vessel.rateVlsfo
                fuelOther = eqlhv[0]*(fuelVessel+fuelAux)*vessel.rateFuelType
                fuelTotal[0] += fuelVlsfo
                fuelTotal[int(vessel.fuelType)] += fuelOther
                vessel.data.fuel[0] = fuelVlsfo
                vessel.data.fuel[int(vessel.fuelType)] = fuelOther
                rebate, fee1, fee2 = regulator.rebateFeeFn(market, vessel)
                rebateTotal += rebate
                fee1Total += fee1
                fee2Total += fee2
                vessel.data.rebate = rebate
                vessel.data.fee1 = fee1
                vessel.data.fee2 = fee2
                profit = sales-costTotal+rebate-fee1-fee2
                vessel.data.profit = profit
                numVesselTotal[int(vessel.fuelType)] += 1
                vessel.data.numVessel[int(vessel.fuelType)] = 1
                if vessel.yearDelivered == market.yearCurrent:
                    numVesselNewTotal[int(vessel.fuelType)] += 1
                    vessel.data.numVesselNew[int(vessel.fuelType)] = 1
                else:
                    vessel.data.numVesselNew = np.zeros(5).astype(float)
        fee2Left = max([0, self.data.fee2-self.data.rebatePool2])
        rebatePool2Total = max([0, self.data.rebatePool1-fee2Left])
        fee2Left = max([0, fee2Left-self.data.rebatePool1])
        rebatePool1Total = max([0, self.data.rebate-fee2Left])
        fee2OffsetTotal = max([0, fee2Total-rebateTotal-rebatePool1Total-rebatePool2Total])
        profitTotal = salesTotal-costFuelTotal-costVesselTotal-costVariableTotal-costOtherTotal-fee1Total-fee2OffsetTotal
        dataTotal = np.array([market.yearInitial, market.yearCurrent, market.yearFinal, market.supply, market.demand, market.rateFreight]).astype(float)
        dataTotal = np.concatenate([dataTotal, market.priceFuel])
        dataTotal = np.append(dataTotal, [supplyTotal, ghgTotal, salesTotal, costFuelTotal, costVesselTotal, costVariableTotal, costOtherTotal, costTotalTotal, rebateTotal, rebatePool1Total, rebatePool2Total, fee1Total, fee2Total, profitTotal])
        dataTotal = np.concatenate([dataTotal, numVesselTotal, numVesselNewTotal, fuelTotal])
        self.data.supply = supplyTotal
        self.data.ghg = ghgTotal
        self.data.sales = salesTotal
        self.data.costFuel = costFuelTotal
        self.data.costVessel = costVesselTotal
        self.data.costVariable = costVariableTotal
        self.data.costOther = costOtherTotal
        self.data.costTotal = costTotalTotal
        self.data.rebate = rebateTotal
        self.data.rebatePool1 = rebatePool1Total
        self.data.rebatePool2 = rebatePool2Total
        self.data.fee1 = fee1Total
        self.data.fee2 = fee2Total
        self.data.profit = profitTotal
        self.data.numVessel = numVesselTotal
        self.data.numVesselNew = numVesselNewTotal
        self.data.fuel = fuelTotal
        dataTotal = np.concatenate([dataTotal, regulator.eexi, regulator.eedi, market.gfsAtt])
        dataTotal = np.append(dataTotal, [regulator.gfsReq1, regulator.gfsReq2, regulator.rateFee1, regulator.rateFee2, regulator.rateRebate])
        return dataTotal
    
class Vessel:
    def __init__(self, yearDelivered, fuelType, rateVlsfo, ready, size, speed, availability):
        self.yearDelivered = yearDelivered
        self.fuelType = fuelType
        self.rateVlsfo = rateVlsfo
        self.rateFuelType = 1.0-self.rateVlsfo
        self.ready = ready #0=Dual-fuel, 1=LNG-ready, 2=Methanol-ready, 3=Ammonia-ready
        self.size = size
        self.speed = speed
        self.availability = availability
        self.data = Data()
        self.costVesselCapexFull = costVesselList[int(self.fuelType)][0]*(const["kVesselBasic1"]*self.size+const["kVesselBasic2"])*costVesselList[int(self.ready)][1]

    def activateVesselFn(self, yearInitial, yearCurrent, regulator):
        if self.yearDelivered+const["yearVesselLife"] <= yearCurrent:
            self.availability = 2
        elif self.yearDelivered <= yearCurrent:
            self.availability = 1
            if yearCurrent == yearInitial-1:
                self.speed = self.speedMaxFn(yearCurrent, regulator)
        else:
            if yearCurrent == yearInitial-1:
                self.speed = self.speedMaxFn(self.yearDelivered, regulator)
    
    def optimizeRateVlsfoFn(self, market, regulator):
        rateVlsfo = rateVlsfoMin[int(self.fuelType)]
        rateVlsfoOptimal = rateVlsfoMin[int(self.fuelType)]
        profitMax = 0
        while rateVlsfo <= 1.0:
            vesselInput = Vessel(self.yearDelivered, self.fuelType, rateVlsfo, self.ready, self.size, self.speed, self.availability)
            vesselInput.speed = vesselInput.speedMaxFn(market.yearCurrent, regulator)
            sales = vesselInput.salesFn(market.rateFreight)
            costFuel = vesselInput.costFuelFn(market.priceFuel)
            costVesselCapexTemp, costVesselOpex = vesselInput.costVesselFn()
            if (vesselInput.yearDelivered <= market.yearCurrent) and (vesselInput.yearDelivered+const["yearVesselLoan"] > market.yearCurrent):
                costVesselCapex = self.costVesselCapexFull*(1+const["rateInterest"])/const["yearVesselLoan"]
            else:
                costVesselCapex = 0
            costVessel = costVesselCapex+costVesselOpex
            costVariable = vesselInput.costVariableFn()
            costOther = vesselInput.costOtherFn()
            fuelVessel, fuelAux = vesselInput.fuelFn()
            vesselInput.data.fuel[0] = eqlhv[0]*(fuelVessel+fuelAux)*vesselInput.rateVlsfo
            vesselInput.data.fuel[int(vesselInput.fuelType)] = eqlhv[0]*(fuelVessel+fuelAux)*vesselInput.rateFuelType
            rebate, fee1, fee2 = regulator.rebateFeeFn(market, vesselInput)
            profit = sales-costFuel-costVessel-costVariable-costOther+rebate-fee1-fee2
            if profit > profitMax:
                profitMax = profit
                rateVlsfoOptimal = rateVlsfo
            rateVlsfo += 0.05
            rateVlsfo = round(rateVlsfo, 2)
        return rateVlsfoOptimal
    
    def speedMaxFn(self, year, regulator):
        for indexSpeed in range(int(const["speedMax"]-const["speedMin"])+2):
            speedMax = const["speedMax"]-indexSpeed
            vesselInput = Vessel(self.yearDelivered, self.fuelType, self.rateVlsfo, self.ready, self.size, speedMax, self.availability)
            eexiReq = regulator.eexiReqFn(year, vesselInput)
            eexiAtt = regulator.eexiAttFn(vesselInput)
            if eexiAtt <= eexiReq:
                break
        if speedMax < const["speedMin"]:
            speedMax = const["speedMin"]
            print("EEDI/EEXI violation")
        return speedMax
    
    def retroFitFn(self, market):
        if self.ready == 1:
            decay_factor = (1-const["thetaLng"]*market.dt)**(market.yearCurrent-market.yearInitial)
            priceFuelMean = decay_factor*const["priceLngInitial"]+(1-decay_factor)*const["muLng"]
            priceFuelMean = min([priceFuelMean, market.priceFuel[0]])
        elif self.ready == 2:
            decay_factor = (1-const["thetaMethanol"]*market.dt)**(market.yearCurrent-market.yearInitial)
            priceFuelMean = decay_factor*const["priceMethanolInitial"]+(1-decay_factor)*const["muMethanol"]
        elif self.ready == 3:
            decay_factor = (1-const["thetaAmmonia"]*market.dt)**(market.yearCurrent-market.yearInitial)
            priceFuelMean = decay_factor*const["priceAmmoniaInitial"]+(1-decay_factor)*const["muAmmonia"]
        if market.priceFuel[int(self.ready)] < priceFuelMean:
            self.speed = 0
            self.fuelType = self.ready
            self.ready = 0

    def supplyFn(self):
        supply = math.floor(self.size*(1-tank[int(self.fuelType)]))*self.speed*const["daysYear"]*const["hoursDay"]*const["rateRun"]
        return supply

    def ghgFn(self, gfsAtt):
        fuelVessel, fuelAux = self.fuelFn()
        fuelVlsfo = eqlhv[0]*(fuelVessel+fuelAux)*self.rateVlsfo
        fuelOther = eqlhv[0]*(fuelVessel+fuelAux)*self.rateFuelType
        ghg = fuelVlsfo*gfsAtt[0]/1000+fuelOther*gfsAtt[int(self.fuelType)]/1000
        return ghg
    
    def salesFn(self, rateFreight):
        teuTrip = self.supplyFn()*const["rateOccupancy"]/const["distance"]
        sales = teuTrip*rateFreight
        return sales
    
    def costFuelFn(self, priceFuel):
        fuelVessel, fuelAux = self.fuelFn()
        fuelVlsfo = eqlhv[0]*(fuelVessel+fuelAux)*self.rateVlsfo
        fuelOther = eqlhv[0]*(fuelVessel+fuelAux)*self.rateFuelType
        costFuel = fuelVlsfo*priceFuel[0]+fuelOther*priceFuel[int(self.fuelType)]
        return costFuel

    def costVesselFn(self):
        costVesselCapex = self.costVesselCapexFull*(1+const["rateInterest"])/const["yearVesselLoan"]
        if self.speed == 0:
            costVesselCapex += self.costVesselCapexFull*costVesselList[int(self.ready)][2]
            costVesselOpex = 0
        else:
            costVesselCapexInput = costVesselList[int(self.fuelType)][0]*(const["kVesselBasic1"]*self.size+const["kVesselBasic2"])*costVesselList[int(self.ready)][1]*(1+const["rateInterest"])/const["yearVesselLoan"]
            costVesselOpex = costVesselCapexInput*const["rateOpex"]
        return costVesselCapex, costVesselOpex

    def costVariableFn(self):
        teuTrip = self.supplyFn()*const["rateOccupancyMax"]/const["distance"]
        costVariable = teuTrip*const["costVariable"]
        return costVariable
    
    def costOtherFn(self):
        costOther = self.size*const["costOther"]
        return costOther
    
    # Revise fuel calculation later
    def fuelFn(self):
        dwt = const["kDwt1"]*self.size+const["kDwt2"]
        fld = const["kFld1"]*dwt+const["kFld2"]
        fuelVessel = const["kVessel1"]*self.size**(-0.64)/1000*(fld-(1-const["kVessel2"]*const["rateOccupancy"])*dwt)*fld**(-1/3)*(const["cNM2km"]*self.speed)**2*const["cNM2km"]*const["daysYear"]*const["hoursDay"]*self.speed*const["rateRun"]
        if self.speed > 0:
            fuelAux = const["daysYear"]*const["hoursDay"]*const["rateRun"]/1000*(const["kAux1"]+dwt*const["kAux2"])
        else:
            fuelAux = 0
        return fuelVessel, fuelAux

class Data:
    def __init__(self):
        self.supply = 0.0
        self.ghg = 0.0
        self.sales = 0.0
        self.costFuel = 0.0
        self.costVessel = 0.0
        self.costVariable = 0.0
        self.costOther = 0.0
        self.costTotal = 0.0
        self.rebate = 0.0
        self.rebatePool1 = 0.0
        self.rebatePool2 = 0.0
        self.fee1 = 0.0
        self.fee2 = 0.0
        self.profit = 0.0
        self.numVessel = np.zeros(5).astype(float)
        self.numVesselNew = np.zeros(5).astype(float)
        self.fuel = np.zeros(5).astype(float)

class Regulator:
    def __init__(self, gfs_scenarios=None):
        self.name = 0
        self.eexi = np.array([const["eexiMiddle"], const["eexiLarge"], const["eexiSuperLarge"]]).astype(float)
        self.eedi = np.array([const["eediMiddle"], const["eediLarge"], const["eediSuperLarge"]]).astype(float)
        self.gfsReq1 = 150
        self.gfsReq2 = 150
        self.gfsScenarios = gfs_scenarios or {}
        self.rateRebate = const["rateRebate"]
        self.rateFee1 = const["rateFee1"]
        self.rateFee2 = const["rateFee2"]
    
    def regulateFn(self, market):
        self.gfsReq1, self.gfsReq2 = self.gfsReqFn(market.yearCurrent)
    
    def gfsReqFn(self, year):
        year = int(year)
        scenario_id = gfs_scenario_for_year(year, self.gfsScenarios)
        if year > 2040 and 2040 in self.gfsScenarios:
            return self._post_2040_relative_gfs_req(year, scenario_id)
        if scenario_id == "freeze_targets":
            freeze_year = gfs_freeze_start_year(year, self.gfsScenarios)
            if freeze_year is not None:
                anchor_scenario = gfs_scenario_for_year(freeze_year, self.gfsScenarios)
                return self._absolute_gfs_req(freeze_year, anchor_scenario)
        return self._absolute_gfs_req(year, scenario_id)

    def _absolute_gfs_req(self, year, scenario_id):
        direct_reduction, base_reduction = scenario_reduction_rates_for_year(int(year), scenario_id)
        return gfs_targets(
            direct_reduction,
            base_reduction,
            scenario_id,
            regulated=year >= const["yearRegulation"],
        )

    def _post_2040_relative_gfs_req(self, year, scenario_id):
        previous_scenario = gfs_scenario_for_year(2040, self.gfsScenarios)
        anchor_direct, anchor_base = self._absolute_gfs_req(2040, previous_scenario)
        if scenario_id == "freeze_targets":
            return anchor_direct, anchor_base

        progress = min(1.0, max(0.0, (int(year) - 2040) / 10.0))
        direct_start = 1 - anchor_direct / GFS_BASELINE
        base_start = 1 - anchor_base / GFS_BASELINE
        direct_increment, base_increment = {
            "accelerated_tightening": (0.24, 0.32),
            "steady_tightening": (0.12, 0.16),
        }.get(scenario_id, (0.12, 0.16))
        direct_reduction = min(0.98, direct_start + direct_increment * progress)
        base_reduction = min(0.98, base_start + base_increment * progress)
        return (
            float(GFS_BASELINE * (1 - direct_reduction)),
            float(GFS_BASELINE * (1 - base_reduction)),
        )
    
    def rebateFeeFn(self, market, vessel):
        rebate = 0
        fee1 = 0
        fee2 = 0
        if market.yearCurrent >= const["yearRegulation"]:
            gfsAtt = market.gfsAtt[0]*vessel.rateVlsfo+market.gfsAtt[int(vessel.fuelType)]*vessel.rateFuelType
            fuel = np.sum(vessel.data.fuel)
            if gfsAtt < self.gfsReq1:
                rebate = (self.gfsReq1-gfsAtt)*fuel/1000*self.rateRebate
            else:
                if gfsAtt < self.gfsReq2:
                    fee1 = (gfsAtt-self.gfsReq1)*fuel/1000*self.rateFee1
                else:
                    fee1 = (self.gfsReq2-self.gfsReq1)*fuel/1000*self.rateFee1
                    fee2 = (gfsAtt-self.gfsReq2)*fuel/1000*self.rateFee2
        return rebate, fee1, fee2
    
    def eexiReqFn(self, year, vessel):
        if (year >= const["yearPhase3"]) and (vessel.yearDelivered-const["yearVesselBuild"] < const["yearEedi"]):
            eexiEedi = self.eexi
        else:
            eexiEedi = self.eedi
        dwt = const["kDwt1"]*vessel.size+const["kDwt2"]
        if vessel.size <= const["eexiLargeMin"]:
            eexiReq = (1-eexiEedi[0])*const["kEexi1"]*dwt**const["kEexi2"]
        elif vessel.size <= const["eexiLargeMax"]:
            eexiReq = (1-eexiEedi[1])*const["kEexi1"]*dwt**const["kEexi2"]
        else:
            eexiReq = (1-eexiEedi[2])*const["kEexi1"]*dwt**const["kEexi2"]
        return eexiReq
    
    def eexiAttFn(self, vessel):
        dwt = const["kDwt1"]*vessel.size+const["kDwt2"]
        if dwt <= const["kMcrKink"]:
            mcrM = const["kMcr1"]*dwt+const["kMcr2"]
        else:
            mcrM = const["kMcr3"]
        p = const["kP1"]*mcrM+const["kP2"]
        co2Vessel_weighted = co2Vessel[0]*vessel.rateVlsfo+co2Vessel[int(vessel.fuelType)]*vessel.rateFuelType
        co2Aux_weighted = co2Aux[0]*vessel.rateVlsfo+co2Aux[int(vessel.fuelType)]*vessel.rateFuelType
        eexiAtt = 1/0.7/dwt/vessel.speed*(co2Vessel_weighted*0.75*(vessel.speed/const["speedMaxEexi"])**3*mcrM*const["sfcM"]+co2Aux_weighted*p*const["sfcA"])
        return eexiAtt
