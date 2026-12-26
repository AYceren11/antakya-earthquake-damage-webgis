<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0" 
 xsi:schemaLocation="http://www.opengis.net/sld StyledLayerDescriptor.xsd" 
 xmlns="http://www.opengis.net/sld" 
 xmlns:ogc="http://www.opengis.net/ogc" 
 xmlns:xlink="http://www.w3.org/1999/xlink" 
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <NamedLayer>
    <Name>antakya_bina_hasar_durumu</Name>
    <UserStyle>
      <Title>Deprem Sonrası Bina Hasar Sınıflandırması</Title>
      <Abstract>Sentinel-2 Delta Albedo ve SWIR analizi ile hasar sınıfları</Abstract>
      <FeatureTypeStyle>
        <!-- AĞIR HASARLI / YIKIK -->
        <Rule>
          <Name>AgirHasarliYikik</Name>
          <Title>Ağır Hasarlı / Yıkık</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>hasar_sinifi</ogc:PropertyName>
              <ogc:Literal>Ağır Hasarlı / Yıkık</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#E53E3E</CssParameter>
              <CssParameter name="fill-opacity">0.85</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#9B2C2C</CssParameter>
              <CssParameter name="stroke-width">1.5</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>

        <!-- KISMİ HASARLI -->
        <Rule>
          <Name>KismiHasarli</Name>
          <Title>Kısmi Hasarlı</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>hasar_sinifi</ogc:PropertyName>
              <ogc:Literal>Kısmi Hasarlı</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#DD6B20</CssParameter>
              <CssParameter name="fill-opacity">0.80</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#9C4221</CssParameter>
              <CssParameter name="stroke-width">1.0</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>

        <!-- HASARSIZ / AZ HASARLI -->
        <Rule>
          <Name>Hasarsiz</Name>
          <Title>Hasarsız / Az Hasarlı</Title>
          <ogc:Filter>
            <ogc:PropertyIsEqualTo>
              <ogc:PropertyName>hasar_sinifi</ogc:PropertyName>
              <ogc:Literal>Hasarsız / Az Hasarlı</ogc:Literal>
            </ogc:PropertyIsEqualTo>
          </ogc:Filter>
          <PolygonSymbolizer>
            <Fill>
              <CssParameter name="fill">#38A169</CssParameter>
              <CssParameter name="fill-opacity">0.75</CssParameter>
            </Fill>
            <Stroke>
              <CssParameter name="stroke">#22543D</CssParameter>
              <CssParameter name="stroke-width">0.8</CssParameter>
            </Stroke>
          </PolygonSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
