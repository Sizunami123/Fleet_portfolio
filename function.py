import numpy as np
import pandas as pd
import datetime
from pathlib import Path
from paths import configure_matplotlib_cache, parameter_file
from portfolio import portfolio_slug

configure_matplotlib_cache()

import matplotlib.pyplot as plt

csvInputIndices = pd.read_csv(parameter_file("index.csv"), index_col=0)
csvInputConst = pd.read_csv(parameter_file("constant.csv"), index_col=0)
index = csvInputIndices["Index"].to_dict()
const = csvInputConst["Value"].to_dict()

def showVesselListFn(shippingCompany):
    np.set_printoptions(suppress=True, threshold=10000)
    print(["Year", "Fuel", "VLSFO rate", "Ready", "Size", "Speed", "Availability"])
    for vessel in shippingCompany.vesselList:
        print([vessel.yearDelivered, vessel.fuelType, vessel.rateVlsfo, vessel.ready, vessel.size, vessel.speed, vessel.availability])
    print("---------------------------------------------------------")

#パラメータ設定用
def print_average_cost_shares_and_profit(database):
    cost_fuel = database[:, index["costFuel"]]
    cost_vessel = database[:, index["costVessel"]]
    cost_variable = database[:, index["costVariable"]]
    cost_other = database[:, index["costOther"]]
    cost_total = database[:, index["costTotal"]]
    sales = database[:, index["sales"]]
    profit = database[:, index["profit"]]

    with np.errstate(divide="ignore", invalid="ignore"):
        fuel_share = np.where(cost_total != 0, cost_fuel / cost_total, 0.0)
        vessel_share = np.where(cost_total != 0, cost_vessel / cost_total, 0.0)
        variable_share = np.where(cost_total != 0, cost_variable / cost_total, 0.0)
        other_share = np.where(cost_total != 0, cost_other / cost_total, 0.0)
        profit_margin = np.where(sales != 0, profit / sales, 0.0)

    print("平均コスト比率（全費用に占める割合）")
    print(f"  Fuel cost      : {np.mean(fuel_share) * 100:.2f}%")
    print(f"  Vessel cost    : {np.mean(vessel_share) * 100:.2f}%")
    print(f"  Variable cost  : {np.mean(variable_share) * 100:.2f}%")
    print(f"  Other cost     : {np.mean(other_share) * 100:.2f}%")
    print(f"平均利益率（profit / sales）: {np.mean(profit_margin) * 100:.2f}%")

def showGraphFn(database):
    
    # Others
    figOther = plt.figure(figsize=(22.40, 11.70))
    plt.subplots_adjust(left=0.07, right=0.98, wspace=0.3, hspace=0.35)
    figOther.suptitle("Fuel price and Freight rate")

    x = np.arange(database[0][index["yearInitial"]], database[0][index["yearFinal"]]+1, 1)
    fig = figOther.add_subplot(int(const["lineOther"]), int(const["colOther"]), 1, xlabel="Year", ylabel="Fuel price [$/GJ]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Fuel price")
    a = database[:, index["priceFuelVlsfo"]]
    fig.plot(x, a, color="dodgerblue", label="VLSFO", lw=3)
    b = database[:, index["priceFuelLng"]]
    fig.plot(x, b, color="gold", label="LNG", lw=3)
    c = database[:, index["priceFuelCh3oh"]]
    fig.plot(x, c, color="crimson", label="Methanol", lw=3)
    '''
    cHigh = np.linspace(118, 82, len(x)).astype(float)
    fig.plot(x, cHigh, color="crimson", lw=2, linestyle="dashed", label="Predicted methanol (high)")
    cLow = np.linspace(18, 18, len(x)).astype(float)
    fig.plot(x, cLow, color="crimson", lw=2, linestyle="dashed", label="Predicted methanol (low)")
    '''
    d = database[:, index["priceFuelNh3"]]
    fig.plot(x, d, color="green", label="Ammonia", lw=3)
    '''
    dHigh = np.linspace(82, 65, len(x)).astype(float)
    fig.plot(x, dHigh, color="green", lw=2, linestyle="dashed", label="Predicted ammonia (high)")
    dLow = np.linspace(13, 13, len(x)).astype(float)
    fig.plot(x, dLow, color="green", lw=2, linestyle="dashed", label="Predicted ammonia (low)")
    '''
    fig.legend()
    plt.ylim(0, 90)

    fig = figOther.add_subplot(int(const["lineOther"]), int(const["colOther"]), 2, xlabel="Year", ylabel="Freight rate [$/TEU⋅NM]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Freight rate")
    y = database[:, index["rateFreight"]]
    fig.plot(x, y, color="m", lw=3, label="Freight rate")
    fig.legend()
    plt.ylim(600, 2000)

    fig = figOther.add_subplot(int(const["lineOther"]), int(const["colOther"]), 3, xlabel="Year", ylabel="GFI [gCO2eq/MJ]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("GFS")
    y = database[:, index["gfsReq1"]]
    fig.plot(x, y, lw=3, label="Direct Compliance Target")
    w = database[:, index["gfsReq2"]]
    fig.plot(x, w, lw=3, label="Base Target")
    fig.legend()
    plt.xlim(database[0][index["yearInitial"]]-1.5, database[0][index["yearFinal"]]+1.5)
    plt.ylim(0, 100)

    fig = figOther.add_subplot(int(const["lineOther"]), int(const["colOther"]), 4, xlabel="Year", ylabel="GFI [gCO2eq/MJ]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("WtW GFI")
    a = database[:, index["gfsAttVlsfo"]]
    fig.plot(x, a, color="dodgerblue", label="VLSFO", lw=3)
    b = database[:, index["gfsAttLng"]]
    fig.plot(x, b, color="gold", label="LNG", lw=3)
    c = database[:, index["gfsAttCh3oh"]]
    fig.plot(x, c, color="crimson", label="Methanol", lw=3)
    d = database[:, index["gfsAttNh3"]]
    fig.plot(x, d, color="green", label="Ammonia", lw=3)
    fig.legend()
    plt.ylim(0, 100)

    # Number and percentage of new vessels
    figVessel = plt.figure(figsize=(22.40, 11.70))
    plt.subplots_adjust(left=0.07, right=0.98, wspace=0.3, hspace=0.35)
    figVessel.suptitle("Number and percentage of total/new vessels")

    fuelTypeList = [["VLSFO", "LNG", "Methanol", "Ammonia"], ["dodgerblue", "gold", "crimson", "green"]]
    fig = figVessel.add_subplot(int(const["lineVessel"]), int(const["colVessel"]), 1, xlabel="Year", ylabel="Number of new vessels [-]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Number of new vessels")
    height = np.zeros(len(database))
    for indexFuelType in range(len(fuelTypeList[0])):
        y = database[:, index["numVesselVlsfoNew"]+indexFuelType]
        fig.bar(x, y, bottom=height, label=fuelTypeList[0][indexFuelType], color=fuelTypeList[1][indexFuelType])
        height += y
        fig.legend()
    
    fig = figVessel.add_subplot(int(const["lineVessel"]), int(const["colVessel"]), 2, xlabel="Year", ylabel="Percentage of vessels [-]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Percentage of new vessels")
    height = np.zeros(len(database))
    for indexFuelType in range(len(fuelTypeList[0])):
        y = database[:, index["numVesselVlsfoNew"]+indexFuelType]/(database[:, index["numVesselVlsfoNew"]]+database[:, index["numVesselLngNew"]]+database[:, index["numVesselCh3ohNew"]]+database[:, index["numVesselNh3New"]])
        fig.bar(x, y, bottom=height, label=fuelTypeList[0][indexFuelType], color=fuelTypeList[1][indexFuelType])
        height += y
        fig.legend()
    
    fig = figVessel.add_subplot(int(const["lineVessel"]), int(const["colVessel"]), 3, xlabel="Year", ylabel="Number of vessels [-]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Number of vessels")
    height = np.zeros(len(database))
    for indexFuelType in range(len(fuelTypeList[0])):
        y = database[:, index["numVesselVlsfo"]+indexFuelType]
        fig.bar(x, y, bottom=height, label=fuelTypeList[0][indexFuelType], color=fuelTypeList[1][indexFuelType])
        height += y
        fig.legend()
    
    fig = figVessel.add_subplot(int(const["lineVessel"]), int(const["colVessel"]), 4, xlabel="Year", ylabel="Percentage of vessels [-]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Percentage of vessels")
    height = np.zeros(len(database))
    for indexFuelType in range(len(fuelTypeList[0])):
        y = database[:, index["numVesselVlsfo"]+indexFuelType]/(database[:, index["numVesselVlsfo"]]+database[:, index["numVesselLng"]]+database[:, index["numVesselCh3oh"]]+database[:, index["numVesselNh3"]])
        fig.bar(x, y, bottom=height, label=fuelTypeList[0][indexFuelType], color=fuelTypeList[1][indexFuelType])
        height += y
        fig.legend()

    # Result
    figResult = plt.figure(figsize=(22.40, 11.70))
    plt.subplots_adjust(left=0.07, right=0.98, wspace=0.3, hspace=0.35)
    figResult.suptitle("Final Results")

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), 1, xlabel="Year", ylabel="Demand and supply [TEU⋅NM]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Demand and supply")
    height = np.zeros(len(database))
    y = database[:, index["supply"]]
    fig.bar(x, y, bottom=height, label="Shipping company")
    height += y
    w = database[:, index["supplyMarket"]]
    fig.bar(x, w-y, bottom=height, label="Total supply")
    z = database[:, index["demand"]]
    fig.plot(x, z, color="k", lw=3, label="Demand")
    fig.legend()

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), 2, xlabel="Year", ylabel="GHG emission [tCO2eq]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("GHG emission")
    y = database[:, index["ghg"]]
    fig.bar(x, y, label="Shipping company")
    fig.legend()
    ghgTotal = y[0]
    ghg2008 = ghgTotal*const["rateGhg2008"]
    ghg2030 = np.full(len(x), None).astype(float)
    ghg2040 = np.full(len(x), None).astype(float)
    #ghg2050 = np.full(len(x), None).astype(float)
    ghg2030[0:2030-int(database[0][index["yearInitial"]])+1] = np.full(2030-int(database[0][index["yearInitial"]])+1, ghg2008*const["rateGhg2030"]).astype(float)
    ghg2040[0:2040-int(database[0][index["yearInitial"]])+1] = np.full(2040-int(database[0][index["yearInitial"]])+1, ghg2008*const["rateGhg2040"]).astype(float)
    #ghg2050[0:2050-int(database[0][index["yearInitial"]])+1] = np.full(2050-int(database[0][index["yearInitial"]])+1, ghg2008*const["rateGhg2050"]).astype(float)
    fig.plot(x, ghg2030, color="k", lw=3, linestyle="solid", label=str(const["rateGhg2030"]*100)+"% of 2008 level")
    fig.plot(x, ghg2040, color="k", lw=3, linestyle="dashed", label=str(const["rateGhg2040"]*100)+"% of 2008 level")
    #fig.plot(x, ghg2050, color="k", lw=3, label=str(const["rateGhg2050"]*100)+"% of 2008 level")
    plt.ylim(0, 1.5*10**7)
    fig.legend()

    titleList = ["Sales", "Fuel cost", "Shipbuilding cost", "Variable cost", "Other cost"]
    for indexGraph in range(len(titleList)):
        fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), indexGraph+3, xlabel="Year", ylabel=titleList[indexGraph]+" [$]")
        plt.grid(color="gray", linestyle="--")
        fig.set_title(titleList[indexGraph])
        y = database[:, index["sales"]+indexGraph]
        fig.bar(x, y, label="Shipping company")
        fig.legend()

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), int((const["lineResult"]-1)*const["colResult"]), xlabel="Year", ylabel="Rebate [$]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Rebate")
    height = np.zeros(len(database))
    y2 = database[:, index["rebatePool2"]]
    fig.bar(x, y2, bottom=height, label="Pooled rebate from 2 years ago")
    height += y2
    y1 = database[:, index["rebatePool1"]]
    fig.bar(x, y1, bottom=height, label="Pooled rebate from 1 year ago")
    height += y1
    z = database[:, index["rebate"]]
    fig.bar(x, z, bottom=height, label="Rebate")
    fig.legend()

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), int(const["lineResult"]*const["colResult"])-3, xlabel="Year", ylabel="Fee [$]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Fee")
    height = np.zeros(len(database))
    y = database[:, index["fee1"]]
    fig.bar(x, y, bottom=height, label="Fee1")
    height += y
    w = database[:, index["fee2"]]
    fig.bar(x, w, bottom=height, label="Fee2")
    fig.legend()

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), int(const["lineResult"]*const["colResult"])-2, xlabel="Year", ylabel="Profit [$]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Profit")
    y = database[:, index["profit"]]
    fig.bar(x, y, label="Shipping company")
    fig.legend()

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), int(const["lineResult"]*const["colResult"])-1, xlabel="Year", ylabel="Sales and Costs [$]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Sales and costs")
    width = 0.4
    y = database[:, index["sales"]]
    fig.bar(x-width/2, y, width, label="Sales")
    height = np.zeros(len(database))
    costList = ["Fuel cost", "Vessel cost", "Operation cost", "Other costs"]
    for indexCost in range(len(costList)):
        y = database[:, index["costFuel"]+indexCost]
        fig.bar(x+width/2, y, width, bottom=height, label=costList[indexCost])
        height += y
    y = np.maximum(0, database[:, index["fee2"]]-database[:, index["rebate"]]-database[:, index["rebatePool1"]]-database[:, index["rebatePool2"]])
    y += database[:, index["fee1"]]
    fig.bar(x+width/2, y, width, bottom=height, label="Carbon levy")
    fig.legend()

    fig = figResult.add_subplot(int(const["lineResult"]), int(const["colResult"]), int(const["lineResult"]*const["colResult"]), xlabel="Year", ylabel="Regulator's balance [$]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Regulator's balance")
    y = database[:, index["fee1"]]+database[:, index["fee2"]]-database[:, index["rebate"]]
    fig.bar(x, y, color="magenta", label="Regulator's balance")
    fig.legend()
    
    plt.show()
    
    '''
    # Test
    figVessel = plt.figure(figsize=(22.40, 11.70))
    plt.subplots_adjust(left=0.07, right=0.98, wspace=0.3, hspace=0.35)
    figVessel.suptitle("Percentage of Vessels")
    x = np.arange(database[0][0][index["yearInitial"]], database[0][0][index["yearFinal"]]+1, 1)

    for indexAgent in range(len(database)):
        databaseAgent = database[indexAgent]
        fuelTypeList = [["VLSFO", "LNG", "Methanol", "Ammonia"], ["dodgerblue", "gold", "crimson", "green"]]
        fig = figVessel.add_subplot(2, 3, indexAgent+1, xlabel="Year", ylabel="Percentage of vessels [-]")
        plt.grid(color="gray", linestyle="--")
        fig.set_title("Percentage of vessels for Participant "+str(indexAgent+1))
        height = np.zeros(len(databaseAgent))
        for indexFuelType in range(len(fuelTypeList[0])):
            y = databaseAgent[:, index["numVesselVlsfo"]+indexFuelType]/(databaseAgent[:, index["numVesselVlsfo"]]+databaseAgent[:, index["numVesselLng"]]+databaseAgent[:, index["numVesselCh3oh"]]+databaseAgent[:, index["numVesselNh3"]])
            fig.bar(x, y, bottom=height, label=fuelTypeList[0][indexFuelType], color=fuelTypeList[1][indexFuelType])
            height += y
            plt.xlim(databaseAgent[0][index["yearInitial"]]-1.5, databaseAgent[0][index["yearFinal"]]+1.5)
        fig.legend()
    
    figTest = plt.figure(figsize=(22.40, 11.70))
    plt.subplots_adjust(left=0.07, right=0.98, wspace=0.3, hspace=0.35)
    figTest.suptitle("Results")

    fig = figTest.add_subplot(3, 3, 1, xlabel="Year", ylabel="Fuel price [$/GJ]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Fuel price")
    a = database[0][:, index["priceFuelVlsfo"]]
    fig.plot(x, a, color="dodgerblue", label="VLSFO", lw=3)
    b = database[0][:, index["priceFuelLng"]]
    fig.plot(x, b, color="gold", label="LNG", lw=3)
    c = database[0][:, index["priceFuelCh3oh"]]
    fig.plot(x, c, color="crimson", label="Methanol", lw=3)
    d = database[0][:, index["priceFuelNh3"]]
    fig.plot(x, d, color="green", label="Ammonia", lw=3)

    priceVlsfoFuture = np.full(len(x), const["priceVlsfoInitial"])
    priceLngFuture = np.full(len(x), const["priceLngInitial"])
    priceMethanolFuture = np.linspace(const["priceMethanolInitial"], const["priceMethanolMin"], len(x))
    priceAmmoniaFuture = np.linspace(const["priceAmmoniaInitial"], const["priceAmmoniaMin"], len(x))
    fig.plot(x, priceVlsfoFuture, color="dodgerblue", label="Predicted VLSFO", lw=3, linestyle="dashed")
    fig.plot(x, priceLngFuture, color="gold", label="Predicted LNG", lw=3, linestyle="dashed")
    fig.plot(x, priceMethanolFuture, color="crimson", label="Predicted methanol", lw=3, linestyle="dashed")
    fig.plot(x, priceAmmoniaFuture, color="green", label="Predicted ammonia", lw=3, linestyle="dashed")

    fig.legend()
    plt.xlim(database[0][0][index["yearInitial"]]-1.5, database[0][0][index["yearFinal"]]+1.5)
    plt.ylim(0, 90)

    fig = figTest.add_subplot(3, 3, 2, xlabel="Year", ylabel="Freight rate [$/TEU⋅NM]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Freight rate")
    y = database[0][:, index["rateFreight"]]
    fig.plot(x, y, color="m", lw=3, label="Freight rate")
    rateFreightFuture = np.full(len(x), const["rateFreightInitial"])
    fig.plot(x, rateFreightFuture, color="m", lw=3, linestyle="dashed", label="Predicted freight rate")
    fig.legend()
    plt.xlim(database[0][0][index["yearInitial"]]-1.5, database[0][0][index["yearFinal"]]+1.5)
    plt.ylim(500, 1500)

    fig = figTest.add_subplot(3, 3, 3, xlabel="Year", ylabel="Cumlative profit [$]")
    plt.grid(color="gray", linestyle="--")
    fig.set_title("Cumulative profit")
    for indexAgent in range(len(database)):
        y = database[indexAgent][:, index["profit"]].cumsum()
        fig.plot(x, y, lw=3, label="Participant "+str(indexAgent+1))
    fig.legend()
    plt.xlim(database[0][0][index["yearInitial"]]-1.5, database[0][0][index["yearFinal"]]+1.5)

    width = 0.4
    figAll = []
    axisMax = 0
    for indexAgent in range(len(database)):
        databaseAgent = database[indexAgent]
        fig = figTest.add_subplot(3, 3, indexAgent+4, xlabel="Year", ylabel="Sales and Costs [$]")
        plt.grid(color="gray", linestyle="--")
        fig.set_title("Sales and costs for Participant "+str(indexAgent+1))
        y = databaseAgent[:, index["sales"]]
        fig.bar(x-width/2, y, width, label="Sales")
        height = np.zeros(len(databaseAgent))
        costList = ["Fuel cost", "Vessel cost", "Operation cost", "Other costs"]
        for indexCost in range(len(costList)):
            y = databaseAgent[:, index["costFuel"]+indexCost]
            fig.bar(x+width/2, y, width, bottom=height, label=costList[indexCost])
            height += y
        y = np.maximum(0, databaseAgent[:, index["fee2"]]-databaseAgent[:, index["rebate"]]-databaseAgent[:, index["rebatePool1"]]-databaseAgent[:, index["rebatePool2"]])
        y += databaseAgent[:, index["fee1"]]
        fig.bar(x+width/2, y, width, bottom=height, label="Carbon tax")
        fig.legend()
        axis = fig.get_ylim()[1]
        if axis > axisMax:
            axisMax = axis
        figAll.append(fig)
        plt.xlim(databaseAgent[0][index["yearInitial"]]-1.5, databaseAgent[0][index["yearFinal"]]+1.5)
    for fig in figAll:
        fig.set_ylim(0, axisMax)

    plt.show()
'''
    
def saveResultFn(database, portfolio, folder):
    dt = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    columnsDatabase = ["Initial year", "Current year", "Final year", "Total suplly", "Demand", "Freight rate", "VLSFO price", "LNG price", "Methanol price", "Ammonia price", "Hydrogen price", "Supply", "GHG", "Sales", "Fuel cost", "Shipbuilding cost", "Variable cost", "Other cost", "Total cost", "Rebate", "Pooled rebate from 1 year ago", "Pooled rebate from 2 years ago", "Fee1", "Fee2", "Profit", "VLSFO vessel", "Lng vessel", "Methanol vessel", "Ammonia vessel", "Hydrogen vessel", "New VLSFO vessel", "New LNG vessel", "New methanol vessel", "New ammonia vessel", "New hydrogen vessel", "VLSFO fuel", "LNG fuel", "Methanol fuel", "Ammonia fuel", "Hydrogen fuel", "EEXI Middle", "EEXI Large", "EEXI Super Large", "EEDI Middle", "EEDI Large", "EEDI Super Large", "VLSFO WtW GFI", "LNG WtW GFI", "Methanol WtW GFI","Ammonia WtW GFI", "Hydrogen WtW GFI", "GFS requirement1", "GFS requirement2", "Fee rate1", "Fee rate2", "Rebate rate"]
    indexDatabase = list(map(str, np.arange(database[0][index["yearInitial"]], database[0][index["yearFinal"]]+1, 1)))
    databaseOutput = pd.DataFrame(data=database, columns=columnsDatabase, index=indexDatabase)
    databaseOutput.to_csv(folder / ("database_" + portfolio_slug(portfolio) + "_" + dt + ".csv"))
