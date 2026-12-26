<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
 xsi:schemaLocation="http://www.opengis.net/sld StyledLayerDescriptor.xsd"
 xmlns="http://www.opengis.net/sld"
 xmlns:ogc="http://www.opengis.net/ogc"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <NamedLayer>
    <Name>antakya_sektorler</Name>
    <UserStyle>
      <Title>Öncelikli Arama-Kurtarma Sektörleri (DBSCAN)</Title>
      <FeatureTypeStyle>
        <Rule>
          <Name>OperasyonelSektor</Name>
          <Title>Yüksek Öncelikli Arama-Kurtarma Sektörü</Title>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#9333EA</CssParameter>
              <CssParameter name="fill-opacity">0.12</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#A855F7</CssParameter>
              <CssParameter name="stroke-width">2.5</CssParameter>
              <CssParameter name="stroke-dasharray">8 5</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
