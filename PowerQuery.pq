let
    Source = Csv.Document(Web.Contents("https://yuqi-han.github.io/healthcare-responsible-ai-analytics/bi.csv"),[Delimiter=",", Columns=9, Encoding=65001]),
    Fields = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Fields,{{"split",type text},{"market",type text},{"age",type text},{"plan",type text},{"events",Int64.Type},{"flagged",Int64.Type},{"hits",Int64.Type},{"missed",Int64.Type},{"paid_usd",Int64.Type}})
in
    Typed
