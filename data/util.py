import os
import json
import datetime
import requests
import numpy as np
import pandas as pd


def fetch_seasons():
    """
    Fonction qui récupère les données des saisons.  
    Fait un appel à l'API et stocke les données dans la cache. 
    """
    os.makedirs("./cache",exist_ok=True)
    
    response = requests.get("https://lscluster.hockeytech.com/feed/index.php?feed=modulekit&view=seasons&key=446521baf8c38984&client_code=pwhl")
    if response.status_code==200:
        seasons = response.json().get("SiteKit",{}).get("Seasons",[])
        deb, fin = len(seasons), 0
        for i in range(len(seasons)):
            if isinstance(seasons[i],dict) and "season_id" in seasons[i]:
                deb = i
                break
        for i in range(len(seasons),0,-1):
            if isinstance(seasons[i-1],dict) and "season_id" in seasons[i-1]:
                fin = i
                break
        df = pd.DataFrame(seasons[deb:fin])
        if df.shape[0]>0:
            df.set_index("season_id",inplace=True)
        df["started"] = df["start_date"]<datetime.datetime.now().strftime("%Y-%m-%d")
        df[df.started].drop(columns="started").to_csv("./cache/seasons.csv")
    else:
        raise Exception(f"{response.status_code}, {response.reason}")


def get_seasons() -> pd.DataFrame:
    """
    Fonction qui retourne les données des saisons. 

    Sortie
        données des saisons
    """
    if not os.path.exists("./cache/seasons.csv"):
        fetch_seasons()
    return pd.read_csv("./cache/seasons.csv",index_col=0).sort_values("start_date",ascending=False)


def fetch_games(id_saison: int, nom_saison: str):
    """
    Fonction qui récupère les données des parties d'une saison.  
    Fait un appel à l'API et stocke les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/brutes/{nom_saison}",exist_ok=True)
    
    response = requests.get(f"https://lscluster.hockeytech.com/feed/?feed=modulekit&view=schedule&season_id={id_saison}&key=446521baf8c38984&client_code=pwhl")
    if response.status_code==200:
        games = response.json().get("SiteKit",{}).get("Schedule",[])
        deb, fin = len(games), 0
        for i in range(len(games)):
            if isinstance(games[i],dict) and "game_id" in games[i]:
                deb = i
                break
        for i in range(len(games),0,-1):
            if isinstance(games[i-1],dict) and "game_id" in games[i-1]:
                fin = i
                break
        df = pd.DataFrame(games[deb:fin])
        if df.shape[0]>0:
            df.set_index("game_id",inplace=True)
        df.to_csv(f"./cache/brutes/{nom_saison}/games.csv")
    else:
        raise Exception(f"{response.status_code}, {response.reason}")


def process_games(id_saison: int, nom_saison: str):
    """
    Fonction qui traite les données des parties d'une saison.  
    Enregistre les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/traitees/{nom_saison}",exist_ok=True)

    if not os.path.exists(f"./cache/brutes/{nom_saison}/games.csv"):
        fetch_games(id_saison,nom_saison)
    games = pd.read_csv(f"./cache/brutes/{nom_saison}/games.csv",index_col=0)
    games = games[games.final==1]
    columns = ["season_id","date_played","GameDateISO8601","home_team","visiting_team","home_goal_count","visiting_goal_count","period","overtime","game_number","shootout","attendance","final","venue_name","venue_location"]
    df = games[columns].copy()
    df.rename(columns={
        "date_played": "date",
        "GameDateISO8601": "datetime",
        "home_team": "home_team_id",
        "visiting_team": "visiting_team_id",
        "home_goal_count": "home_goals",
        "visiting_goal_count": "visiting_goals",
        "period": "last_period",
    },inplace=True)
    df["venue"] = "(unknown)"
    for i in df.index:
        if df.loc[i,"venue_name"]==df.loc[i,"venue_name"]:
            ind = df.loc[i,"venue_name"].find("|")
            if ind>0:
                df.loc[i,"venue"] = df.loc[i,"venue_name"][:ind-1]+", "+df.loc[i,"venue_location"]
            else:
                df.loc[i,"venue"] = df.loc[i,"venue_name"]+", "+df.loc[i,"venue_location"]
    df["venue_cntry"] = np.where(
        df.venue!="(unknown)",
        np.where(
            df.venue.str[-2:].isin(["ON","QC","NS","NB","PE","NL","MB","SK","AB","BC","YT","NT","NU"]),
            "CAN",
            "USA",
        ),
        "(unknown)",
    )
    df.drop(columns=["venue_name","venue_location"],inplace=True)
    if "Regular" in nom_saison:
        winning_team = []
        losing_team = []
        for i in df.index:
            if df.loc[i,"home_goals"]>df.loc[i,"visiting_goals"]:
                winning_team.append(df.loc[i,"home_team_id"])
                losing_team.append(df.loc[i,"visiting_team_id"])
            elif df.loc[i,"visiting_goals"]>df.loc[i,"home_goals"]:
                winning_team.append(df.loc[i,"visiting_team_id"])
                losing_team.append(df.loc[i,"home_team_id"])
            else:
                winning_team.append(None)
                losing_team.append(None)
        df["winning_team"] = winning_team
        df["losing_team"] = losing_team
    else:
        df["winning_team"] = np.where(df.home_goals>df.visiting_goals,df.home_team_id,np.where(df.visiting_goals>df.home_goals,df.visiting_team_id,None))
        df["losing_team"] = np.where(df.home_goals>df.visiting_goals,df.visiting_team_id,np.where(df.visiting_goals>df.home_goals,df.home_team_id,None))
    df.to_csv(f"./cache/traitees/{nom_saison}/games.csv")


def get_games(id_saison: int, nom_saison: str) -> pd.DataFrame:
    """
    Fonction qui retourne les données des parties d'une saison. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    
    Sortie
        données des parties
    """
    if not os.path.exists(f"./cache/traitees/{nom_saison}/games.csv"):
        process_games(id_saison,nom_saison)
    return pd.read_csv(f"./cache/traitees/{nom_saison}/games.csv",index_col=0).sort_index()


def fetch_teams(id_saison: int, nom_saison: str):
    """
    Fonction qui récupère les données des équipes d'une saison.  
    Fait un appel à l'API et stocke les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/brutes/{nom_saison}",exist_ok=True)
    
    response = requests.get(f"https://lscluster.hockeytech.com/feed/index.php?feed=modulekit&view=teamsbyseason&season_id={id_saison}&key=446521baf8c38984&client_code=pwhl")
    if response.status_code==200:
        teams = response.json().get("SiteKit",{}).get("Teamsbyseason",[])
        deb, fin = len(teams), 0
        for i in range(len(teams)):
            if isinstance(teams[i],dict) and "id" in teams[i]:
                deb = i
                break
        for i in range(len(teams),0,-1):
            if isinstance(teams[i-1],dict) and "id" in teams[i-1]:
                fin = i
                break
        df = pd.DataFrame(teams[deb:fin])
        if df.shape[0]>0:
            df.set_index("id",inplace=True)
        df[df.name.str.lower()!="tbd"].to_csv(f"./cache/brutes/{nom_saison}/teams.csv")
    else:
        raise Exception(f"{response.status_code}, {response.reason}")


def get_teams(id_saison: int, nom_saison: str) -> pd.DataFrame:
    """
    Fonction qui retourne les données des équipes d'une saison. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    
    Sortie
        données des équipes
    """
    if not os.path.exists(f"./cache/brutes/{nom_saison}/teams.csv"):
        fetch_teams(id_saison,nom_saison)
    return pd.read_csv(f"./cache/brutes/{nom_saison}/teams.csv",index_col=0).sort_index()


def fetch_skaters(id_equipe: int, code_equipe: str, id_saison: int, nom_saison: str):
    """
    Fonction qui récupère les données des patineuses d'une saison.  
    Fait un appel à l'API et stocke les données dans la cache. 

    Entrées
        id_equipe: identifiant d'une équipe
        code_equipe: code d'une équipe
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/brutes/{nom_saison}",exist_ok=True)
    
    response = requests.get(f"https://lscluster.hockeytech.com/feed/index.php?feed=modulekit&view=statviewtype&type=skaters&league_id=1&team_id={id_equipe}&season_id={id_saison}&key=446521baf8c38984&client_code=pwhl")
    if response.status_code==200:
        skaters = response.json().get("SiteKit",{}).get("Statviewtype",[])
        deb, fin = len(skaters), 0
        for i in range(len(skaters)):
            if isinstance(skaters[i],dict) and "player_id" in skaters[i]:
                deb = i
                break
        for i in range(len(skaters),0,-1):
            if isinstance(skaters[i-1],dict) and "player_id" in skaters[i-1]:
                fin = i
                break
        df = pd.DataFrame(skaters[deb:fin])
        if df.shape[0]>0:
            df.set_index("player_id",inplace=True)
        df.to_csv(f"./cache/brutes/{nom_saison}/skaters_{code_equipe}.csv")
    else:
        raise Exception(f"{response.status_code}, {response.reason}")


def fetch_goalies(id_equipe: int, code_equipe: str, id_saison: int, nom_saison: str):
    """
    Fonction qui récupère les données des gardiennes d'une saison.  
    Fait un appel à l'API et stocke les données dans la cache. 

    Entrées
        id_equipe: identifiant d'une équipe
        code_equipe: code d'une équipe
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/brutes/{nom_saison}",exist_ok=True)
    
    response = requests.get(f"https://lscluster.hockeytech.com/feed/index.php?feed=modulekit&view=statviewtype&type=goalies&league_id=1&team_id={id_equipe}&season_id={id_saison}&key=446521baf8c38984&client_code=pwhl")
    if response.status_code==200:
        goalies = response.json().get("SiteKit",{}).get("Statviewtype",[])
        deb, fin = len(goalies), 0
        for i in range(len(goalies)):
            if isinstance(goalies[i],dict) and "player_id" in goalies[i]:
                deb = i
                break
        for i in range(len(goalies),0,-1):
            if isinstance(goalies[i-1],dict) and "player_id" in goalies[i-1]:
                fin = i
                break
        df = pd.DataFrame(goalies[deb:fin])
        if df.shape[0]>0:
            df.set_index("player_id",inplace=True)
        df.to_csv(f"./cache/brutes/{nom_saison}/goalies_{code_equipe}.csv")
    else:
        raise Exception(f"{response.status_code}, {response.reason}")


def process_skaters(id_saison: int, nom_saison: str):
    """
    Fonction qui traite les données des patineuses d'une saison.  
    Enregistre les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/traitees/{nom_saison}",exist_ok=True)
    
    if not os.path.exists(f"./cache/brutes/{nom_saison}/teams.csv"):
        fetch_teams(id_saison,nom_saison)
    teams = pd.read_csv(f"./cache/brutes/{nom_saison}/teams.csv",index_col=0)
    df = pd.DataFrame()
    columns = ["first_name","last_name","name","active","height","weight","shoots","position","rookie","jersey_number","team_id","birthdate","birthcntry","games_played","overtime_goals","goals","shots","hits","shots_blocked_by_player","assists","points","power_play_goals","power_play_assists","power_play_points","short_handed_goals","short_handed_assists","short_handed_points","shootout_goals","shootout_attempts","player_image"]
    for i in teams.index:
        if not os.path.exists(f"./cache/brutes/{nom_saison}/skaters_{teams.loc[i,'code']}.csv"):
            fetch_skaters(i,teams.loc[i,"code"],id_saison,nom_saison)
        temp = pd.read_csv(f"./cache/brutes/{nom_saison}/skaters_{teams.loc[i,'code']}.csv",index_col=0)
        if temp.shape[0]>0:
            temp = temp[columns].copy()
            temp.rename(columns={"name": "player_name", "shots_blocked_by_player": "shots_blocked"},inplace=True)
            df = pd.concat((df,temp))
    df["birthcntry"] = df.birthcntry.fillna("(unknown)")
    df["position"] = np.where(df.position.str.contains("D"),"D",np.where(df.position.str.contains("W")+df.position.str.contains("C"),"F",df.position))
    df["birthyear"] = df.birthdate.str[-4:].astype(int)
    df["age"] = int(nom_saison[:4])-df["birthyear"]
    df["feet"] = None
    df["inches"] = None
    df["height_cm"] = None
    df["w_height_cm"] = None
    df.reset_index(inplace=True)
    for i in df.index:
        if df.loc[i,"height"]==df.loc[i,"height"]:
            df.loc[i,"height"] = df.loc[i,"height"].replace("\"","")
            df.loc[i,"height"] = df.loc[i,"height"].replace("’","'")
            df.loc[i,"height"] = df.loc[i,"height"].replace("''","")
            df.loc[i,"height"] = df.loc[i,"height"].replace("”","")
            delim = df.loc[i,"height"].find("'")
            df.loc[i,"feet"] = int(df.loc[i,"height"][:delim])
            delim2 = df.loc[i,"height"].find("'",delim+1)
            if len(df.loc[i,"height"])>delim+1:
                if delim2>delim:
                    df.loc[i,"inches"] = int(df.loc[i,"height"][delim+1:delim2])
                else:
                    df.loc[i,"inches"] = int(df.loc[i,"height"][delim+1:])
            else:
                df.loc[i,"inches"] = 0
            df.loc[i,"height_cm"] = (12*df.loc[i,"feet"]+df.loc[i,"inches"])*2.54
            df.loc[i,"w_height_cm"] = df.loc[i,"height_cm"]*df.loc[i,"games_played"]
    df.drop(columns=["feet","inches","birthyear"],inplace=True)
    df["season_id"] = id_saison
    df["player_id"] = df.player_id.astype(str)+"-"+df.team_id.astype(str)
    df.set_index("player_id",inplace=True)
    df.to_csv(f"./cache/traitees/{nom_saison}/skaters.csv")


def process_goalies(id_saison: int, nom_saison: str):
    """
    Fonction qui traite les données des gardiennes d'une saison.  
    Enregistre les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/traitees/{nom_saison}",exist_ok=True)
    
    if not os.path.exists(f"./cache/brutes/{nom_saison}/teams.csv"):
        fetch_teams(id_saison,nom_saison)
    teams = pd.read_csv(f"./cache/brutes/{nom_saison}/teams.csv",index_col=0)
    df = pd.DataFrame()
    columns = ["rookie","first_name","last_name","name","active","height","weight","position","jersey_number","catches","team_id","birthdate","birthcntry","games_played","saves","shots","goals_against","shutouts","wins","total_losses","shootout_goals_against","shootout_saves","shootout_attempts","goals","assists","points","player_image"]
    for i in teams.index:
        if not os.path.exists(f"./cache/brutes/{nom_saison}/goalies_{teams.loc[i,'code']}.csv"):
            fetch_goalies(i,teams.loc[i,"code"],id_saison,nom_saison)
        temp = pd.read_csv(f"./cache/brutes/{nom_saison}/goalies_{teams.loc[i,'code']}.csv",index_col=0)
        if temp.shape[0]>0:
            temp = temp[columns].copy()
            temp.rename(columns={"name": "player_name", "shots": "shots_against", "total_losses": "losses"},inplace=True)
            df = pd.concat((df,temp))
    df["birthcntry"] = df.birthcntry.fillna("(unknown)")
    df["birthyear"] = df.birthdate.str[-4:].astype(int)
    df["age"] = int(nom_saison[:4])-df["birthyear"]
    df["feet"] = None
    df["inches"] = None
    df["height_cm"] = None
    df["w_height_cm"] = None
    df.reset_index(inplace=True)
    for i in df.index:
        if df.loc[i,"height"]==df.loc[i,"height"]:
            df.loc[i,"height"] = df.loc[i,"height"].replace("\"","")
            df.loc[i,"height"] = df.loc[i,"height"].replace("’","'")
            df.loc[i,"height"] = df.loc[i,"height"].replace("''","")
            df.loc[i,"height"] = df.loc[i,"height"].replace("”","")
            delim = df.loc[i,"height"].find("'")
            df.loc[i,"feet"] = int(df.loc[i,"height"][:delim])
            if len(df.loc[i,"height"])>delim+1:
                df.loc[i,"inches"] = int(df.loc[i,"height"][delim+1:])
            else:
                df.loc[i,"inches"] = 0
            df.loc[i,"height_cm"] = (12*df.loc[i,"feet"]+df.loc[i,"inches"])*2.54
            df.loc[i,"w_height_cm"] = df.loc[i,"height_cm"]*df.loc[i,"games_played"]
    df.drop(columns=["feet","inches","birthyear"],inplace=True)
    df["season_id"] = id_saison
    df["player_id"] = df.player_id.astype(str)+"-"+df.team_id.astype(str)
    df.set_index("player_id",inplace=True)
    df.to_csv(f"./cache/traitees/{nom_saison}/goalies.csv")


def process_skaters_all_time():
    """
    Fonction qui traite les données des patineuses (toutes les saisons).  
    Enregistre les données dans la cache. 
    """
    if not os.path.exists("./cache/seasons.csv"):
        fetch_seasons()
    seasons = pd.read_csv("./cache/seasons.csv",index_col=0)
    skaters = pd.DataFrame()
    for id_saison in seasons[seasons.career==1].index:
        if not os.path.exists(f"./cache/traitees/{seasons.loc[id_saison,'season_name']}/skaters.csv"):
            process_skaters(id_saison,seasons.loc[id_saison,"season_name"])
        skaters = pd.concat((skaters,pd.read_csv(f"./cache/traitees/{seasons.loc[id_saison,'season_name']}/skaters.csv")))
    skaters.reset_index(drop=True,inplace=True)

    columns_id = ["player_id","first_name","last_name","player_name","height","weight","shoots","position","birthdate","birthcntry","player_image","height_cm","team_id"]
    columns_sum = ["player_id","games_played","overtime_goals","goals","shots","hits","shots_blocked","assists","points","power_play_goals","power_play_assists","power_play_points","short_handed_goals","short_handed_assists","short_handed_points","shootout_goals","shootout_attempts"]
    skaters_list = skaters[columns_id].drop_duplicates("player_id")
    skaters_list.set_index("player_id",inplace=True)
    skaters_agg = skaters[columns_sum].groupby("player_id").sum()
    skaters2 = pd.merge(skaters_list,skaters_agg,how="left",left_index=True,right_index=True)
    skaters2["goals_avg"] = np.where(skaters2["games_played"]>0,skaters2["goals"]/skaters2["games_played"],0.0)
    skaters2["shots_avg"] = np.where(skaters2["games_played"]>0,skaters2["shots"]/skaters2["games_played"],0.0)
    skaters2["hits_avg"] = np.where(skaters2["games_played"]>0,skaters2["hits"]/skaters2["games_played"],0.0)
    skaters2["shots_blocked_avg"] = np.where(skaters2["games_played"]>0,skaters2["shots_blocked"]/skaters2["games_played"],0.0)
    skaters2["assists_avg"] = np.where(skaters2["games_played"]>0,skaters2["assists"]/skaters2["games_played"],0.0)
    skaters2["points_avg"] = np.where(skaters2["games_played"]>0,skaters2["points"]/skaters2["games_played"],0.0)
    skaters2["goals_pct"] = np.where(skaters2["shots"]>0,100*skaters2["goals"]/skaters2["shots"],0.0)
    skaters2["shootout_pct"] = np.where(skaters2["shootout_attempts"]>0,100*skaters2["shootout_goals"]/skaters2["shootout_attempts"],0.0)
    skaters2["birthyear"] = skaters2.birthdate.str[-4:].astype(int)
    skaters2.to_csv("./cache/traitees/skaters.csv")


def process_goalies_all_time():
    """
    Fonction qui traite les données des gardiennes (toutes les saisons).  
    Enregistre les données dans la cache. 
    """
    if not os.path.exists("./cache/seasons.csv"):
        fetch_seasons()
    seasons = pd.read_csv("./cache/seasons.csv",index_col=0)
    goalies = pd.DataFrame()
    for id_saison in seasons[seasons.career==1].index:
        if not os.path.exists(f"./cache/traitees/{seasons.loc[id_saison,'season_name']}/goalies.csv"):
            process_goalies(id_saison,seasons.loc[id_saison,"season_name"])
        goalies = pd.concat((goalies,pd.read_csv(f"./cache/traitees/{seasons.loc[id_saison,'season_name']}/goalies.csv")))
    goalies.reset_index(drop=True,inplace=True)

    columns_id = ["player_id","first_name","last_name","player_name","height","weight","catches","position","birthdate","birthcntry","player_image","height_cm","team_id"]
    columns_sum = ["player_id","games_played","saves","shots_against","goals_against","shutouts","wins","losses","shootout_goals_against","shootout_saves","shootout_attempts","goals","assists","points"]
    goalies_list = goalies[columns_id].drop_duplicates("player_id")
    goalies_list.set_index("player_id",inplace=True)
    goalies_agg = goalies[columns_sum].groupby("player_id").sum()
    goalies2 = pd.merge(goalies_list,goalies_agg,how="left",left_index=True,right_index=True)
    goalies2["saves_avg"] = np.where(goalies2["games_played"]>0,goalies2["saves"]/goalies2["games_played"],0.0)
    goalies2["shots_against_avg"] = np.where(goalies2["games_played"]>0,goalies2["shots_against"]/goalies2["games_played"],0.0)
    goalies2["goals_against_avg"] = np.where(goalies2["games_played"]>0,goalies2["goals_against"]/goalies2["games_played"],float("inf"))
    goalies2["saves_pct"] = np.where(goalies2["shots_against"]>0,100*goalies2["saves"]/goalies2["shots_against"],0.0)
    goalies2["wins_pct"] = np.where(goalies2["games_played"]>0,100*goalies2["wins"]/goalies2["games_played"],0.0)
    goalies2["shootout_pct"] = np.where(goalies2["shootout_attempts"]>0,100*goalies2["shootout_saves"]/goalies2["shootout_attempts"],0.0)
    goalies2["birthyear"] = goalies2.birthdate.str[-4:].astype(int)
    goalies2.to_csv("./cache/traitees/goalies.csv")


def get_skaters() -> pd.DataFrame:
    """
    Fonction qui retourne les données des patineuses. 

    Sortie
        données des patineuses
    """
    if not os.path.exists("./cache/traitees/skaters.csv"):
        process_skaters_all_time()
    return pd.read_csv("./cache/traitees/skaters.csv",index_col=0).sort_index()


def get_goalies() -> pd.DataFrame:
    """
    Fonction qui retourne les données des gardiennes. 

    Sortie
        données des gardiennes
    """
    if not os.path.exists("./cache/traitees/goalies.csv"):
        process_goalies_all_time()
    return pd.read_csv("./cache/traitees/goalies.csv",index_col=0).sort_index()


def fetch_game_events(id_partie: int, nom_saison: str):
    """
    Fonction qui récupère les événements des parties d'une saison.  
    Fait un appel à l'API et stocke les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/brutes/{nom_saison}/games",exist_ok=True)
    
    response = requests.get(f"https://lscluster.hockeytech.com/feed/index.php?feed=gc&tab=pxpverbose&game_id={id_partie}&key=446521baf8c38984&client_code=pwhl")
    if response.status_code==200:
        events = response.json().get("GC",{}).get("Pxpverbose",[])
        f = open(f"./cache/brutes/{nom_saison}/games/{id_partie}.json","w")
        json.dump(events,f)
        f.close()
    else:
        raise Exception(f"{response.status_code}, {response.reason}")


def transform_coordinates(x_coord: float, y_coord: float) -> tuple[float,float]:
    """
    Fonction qui transforme les coordonnées d'un tir. 

    Entrées
        x_coord: coordonnée x
        y_coord: coordonnée y

    Sorties
        coordonnées transformées (x, y)
    """
    if x_coord>296.0:
        x = y_coord
        y = x_coord-296.0
    else:
        x = 296.0-y_coord
        y = 296.0-x_coord
    return x, y


def process_shots(id_saison: int, nom_saison: str):
    """
    Fonction qui traite les données des tirs d'une saison.  
    Enregistre les données dans la cache. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    """
    os.makedirs(f"./cache/traitees/{nom_saison}",exist_ok=True)
    
    if not os.path.exists(f"./cache/brutes/{nom_saison}/games.csv"):
        fetch_games(id_saison,nom_saison)
    games = pd.read_csv(f"./cache/brutes/{nom_saison}/games.csv",index_col=0)
    games = games[games.final==1]
    shots = []
    blocked_shots = []
    for id_partie in games.index:
        if not os.path.exists(f"./cache/brutes/{nom_saison}/games/{id_partie}.json"):
            fetch_game_events(id_partie,nom_saison)
        f = open(f"./cache/brutes/{nom_saison}/games/{id_partie}.json","r")
        events = json.load(f)
        f.close()
        for event in events:
            if event.get("game_id")==None:
                event["game_id"] = id_partie
            if event.get("event")=="shot":
                shots.append(event)
            elif event.get("event")=="blocked_shot":
                blocked_shots.append(event)
    columns1 = ["event","id","game_id","player_id","player_team_id","goalie_id","goalie_team_id","home","x_location","y_location","time","period_id","shot_type_description","shot_quality_description","goal_type_name"]
    shots_df = pd.DataFrame(shots)[columns1].copy()
    shots_df["type"] = np.where(shots_df.goal_type_name.isna(),"shot","goal")
    shots_df["seconds"] = 60*shots_df.time.str[:2].astype(int)+shots_df.time.str[-2:].astype(int)
    shots_df.drop(columns=["time"],inplace=True)
    columns2 = ["event","id","game_id","player_id","player_team_id","blocker_player_id","blocker_team_id","home","x_location","y_location","seconds","period_id","shot_type_description","shot_quality_description"]
    blocked_shots_df = pd.DataFrame(blocked_shots)[columns2].copy()
    blocked_shots_df["type"] = "blocked"

    all_shots = pd.concat((shots_df,blocked_shots_df)).reset_index(drop=True)
    all_shots.rename(columns={"event": "event_type", "period_id": "period", "shot_type_description": "shot_type", "shot_quality_description": "shot_quality", "goal_type_name": "goal_type", "blocker_player_id": "blocker_id"},inplace=True)
    all_shots["xCoord"], all_shots["yCoord"] = None, None
    for i in all_shots.index:
        all_shots.loc[i,"xCoord"], all_shots.loc[i,"yCoord"] = transform_coordinates(all_shots.loc[i,"x_location"],all_shots.loc[i,"y_location"])
    all_shots["season_id"] = id_saison
    all_shots["event_id"] = all_shots["id"].astype(str)+"-"+all_shots["game_id"].astype(str)
    all_shots["player_id"] = all_shots["player_id"].astype(str)+"-"+all_shots["player_team_id"].astype(str)
    all_shots["goalie_id"] = all_shots["goalie_id"].astype(str)+"-"+all_shots["goalie_team_id"].astype(str)
    all_shots["blocker_id"] = all_shots["blocker_id"].astype(str)+"-"+all_shots["blocker_team_id"].astype(str)
    all_shots.drop(columns=["id"],inplace=True)
    all_shots.set_index("event_id",inplace=True)
    all_shots.to_csv(f"./cache/traitees/{nom_saison}/shots.csv")


def get_shots(id_saison: int, nom_saison: str) -> pd.DataFrame:
    """
    Fonction qui retourne les données des tirs d'une saison. 

    Entrées
        id_saison: identifiant d'une saison
        nom_saison: nom d'une saison
    
    Sortie
        données des tirs
    """
    if not os.path.exists(f"./cache/traitees/{nom_saison}/shots.csv"):
        process_shots(id_saison,nom_saison)
    return pd.read_csv(f"./cache/traitees/{nom_saison}/shots.csv",index_col=0).sort_values(["game_id","event_id"])
