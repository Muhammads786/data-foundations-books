"""Build only orders/items/products, invoking the original large generator in its exact order."""
from argparse import ArgumentParser
import importlib.util
import json
from pathlib import Path


def main():
    p=ArgumentParser()
    p.add_argument('generator',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    spec=importlib.util.spec_from_file_location('sct_dataset_generator',a.generator)
    g=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    rng=g.np.random.default_rng(2026)
    size=g.SIZES['large']
    mf=g.Manifest()
    g.make_regions()  # no randomness; mirror the generator's prefix
    stores=g.make_stores(rng,size['stores'])
    g.STORE_TZ_LOOKUP.update({r.store_id:g.STATE_TZ[r.state_code] for r in stores.itertuples()})
    categories=g.make_categories()
    suppliers=g.make_suppliers(rng,size['suppliers'])
    products=g.make_products(rng,size['products'],categories,suppliers,mf)
    customers=g.make_customers(rng,size['customers'],mf)
    customers,_=g.evolve_customers(rng,customers,mf)
    clean=customers.copy()
    g.damage_customers(rng,customers.copy(),mf)  # preserve RNG position
    orders=g.make_orders(rng,size,clean,stores,products,mf)
    items=g.make_order_items(rng,orders,products)
    orders=g.finish_orders(rng,orders,items,mf)
    idx=rng.choice(len(items),max(2,int(len(items)*0.0005)),replace=False)
    items.loc[idx,'product_id']=999999
    a.output.mkdir(parents=True,exist_ok=False)
    tables={'orders':orders[['order_id','store_id']],
            'order_items':items[['order_id','line_number','product_id','line_total']],
            'products':products[['product_id','category_id']]}
    for name,frame in tables.items():
        frame.to_parquet(a.output/f'{name}.parquet',index=False,coerce_timestamps='us')
    counts={name:len(frame) for name,frame in tables.items()}
    report={'seed':2026,'dataset_version':g.DATASET_VERSION,'size':'large',
            'rows':counts,
            'top_store_order_rows':{str(k):int(v) for k,v in orders['store_id'].value_counts().head(5).items()}}
    (a.output/'projection.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
if __name__=='__main__':
    main()
