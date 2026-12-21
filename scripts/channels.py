"""Separate channel observations. Do not add these counts to all-access."""
import json
from datetime import datetime
from common import DATA,people,writer
from pages import url

def main():
    with (DATA/"clean/channels.csv").open("w",encoding="utf-8",newline="") as f:
        out=writer(f)
        for pid in ["kobe","zhang_xuefeng"]:
            article=people()[pid]["article"]
            for access in ["desktop","mobile-web","mobile-app"]:
                path=DATA/"raw/pageviews"/access/(article+".json")
                for obs in json.loads(path.read_bytes())["items"]:
                    assert obs["access"]==access and obs["article"]==article
                    day=datetime.strptime(obs["timestamp"],"%Y%m%d%H").date().isoformat()
                    out.writerow([pid,"zhwiki",day,"UTC","daily",pid+"_"+day,"views_"+access,obs["views"],"","","accepted",url(article,access),"auto"])
if __name__=="__main__":
    main()
