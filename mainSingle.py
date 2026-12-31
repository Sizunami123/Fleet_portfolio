import numpy as np
import pandas as pd
import function as fn
import input as ip
import environment as env
from paths import ensure_result_dir, parameter_file
from portfolio import portfolio_slug

csvInputIndices = pd.read_csv(filepath_or_buffer=parameter_file("index.csv"), encoding="utf_8", sep=",", index_col=0)
csvInputConst = pd.read_csv(filepath_or_buffer=parameter_file("constant.csv"), encoding="utf_8", sep=",", index_col=0)
index = csvInputIndices["Index"].to_dict()
const = csvInputConst["Value"].to_dict()
vesselInitial = pd.read_csv(filepath_or_buffer=parameter_file("vesselInitialTest.csv"), encoding="utf_8", sep=",", index_col=0).values.astype(float)

def mainSingleFn(portfolioAll, seed, gfs_scenarios=None):
    yearInitial = int(const["yearInitial"])
    yearFinal = int(const["yearFinal"])
    yearCurrent = yearInitial-1
    sizeData = index["sizeData"]

    regulator = env.Regulator(gfs_scenarios)
    shippingCompany = env.ShippingCompany(vesselInitial, yearInitial, yearCurrent, portfolioAll, regulator)
    market = env.Market(yearInitial, yearCurrent, yearFinal, shippingCompany, seed)
    database = np.zeros((yearFinal-yearInitial+1, sizeData)).astype(float)
    yearCurrent += 1

    while yearCurrent <= yearFinal:
        market.operateInitialFn(yearCurrent)
        regulator.regulateFn(market)
        database = shippingCompany.makeDecisionFn(market, regulator, database)
        market.operateFinalFn()
        if __name__ == "__main__":
            print(yearCurrent, "completed")
        if (yearCurrent == 2030) or (yearCurrent == 2040):
            shippingCompany.portfolioTotalFn()
        yearCurrent += 1
    
    '''
    # Workshop
    regulator = env.Regulator()
    numAgent = int(input("Enter number of participants (e.g., 3): "))
    shippingCompanyList = [env.ShippingCompany(vesselInitial, yearInitial, yearCurrent, portfolio, regulator) for _ in range(numAgent)]
    market = env.Market(yearInitial, yearCurrent, yearFinal, shippingCompanyList[0], seed)
    database = np.full(shape=(numAgent, yearFinal-yearInitial+1, sizeData), fill_value=None, dtype=object).astype(float)
    yearCurrent += 1
    for indexAgent in range(numAgent):
        portfolioNew = input(f"Enter portfolio for Participant {indexAgent+1} (e.g., 3024): ")
        shippingCompanyList[indexAgent].portfolioTotalFn(portfolioNew)

    while yearCurrent <= yearFinal:
        market.operateInitialFn(yearCurrent)
        regulator.regulateFn(market)
        for indexAgent in range(numAgent):
            databaseAgent = database[indexAgent]
            database[indexAgent] = shippingCompanyList[indexAgent].makeDecisionFn(market, regulator, databaseAgent)
        market.operateFinalFn()
        if __name__ == "__main__":
            print(yearCurrent, "completed")
        if (yearCurrent == 2030) or (yearCurrent == 2040):
            fn.showGraphFn(database)
            for indexAgent in range(numAgent):
                portfolioNew = input(f"Enter new portfolio for Participant {indexAgent+1} (e.g., 3024): ")
                shippingCompanyList[indexAgent].portfolioTotalFn(portfolioNew)
        yearCurrent += 1
    '''

    if __name__ == "__main__":
        #fn.showVesselListFn(shippingCompany)
        fn.print_average_cost_shares_and_profit(database) #パラメータ設定用
        fn.showGraphFn(database)

    return shippingCompany, database

if __name__ == "__main__":
    shippingCompany, database = mainSingleFn(ip.portfolioAll, ip.seed)
    if ip.saveResult == 1:
        folderResult = ensure_result_dir()
        folderPortfolio = folderResult / ("portfolio_" + portfolio_slug(ip.portfolioAll))
        folderPortfolio.mkdir(exist_ok=True)
        fn.saveResultFn(database, ip.portfolioAll, folderPortfolio)
