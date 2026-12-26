<?xml version="1.0" encoding="UTF-8"?>
<StyledLayerDescriptor version="1.0.0"
 xsi:schemaLocation="http://www.opengis.net/sld StyledLayerDescriptor.xsd"
 xmlns="http://www.opengis.net/sld"
 xmlns:ogc="http://www.opengis.net/ogc"
 xmlns:xlink="http://www.w3.org/1999/xlink"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <NamedLayer>
    <Name>antakya_delta_albedo</Name>
    <UserStyle>
      <Title>Sentinel-2 ΔAlbedo Yüzey Yansıma Değişimi</Title>
      <FeatureTypeStyle>
        <Rule>
          <RasterSymbolizer>
            <Opacity>0.78</Opacity>
            <ColorMap type="ramp">
              <ColorMapEntry color="#1E3A8A" quantity="-0.08" label="Düşük / Negatif Değişim" opacity="0.25"/>
              <ColorMapEntry color="#10B981" quantity="0.00" label="Stabil Yüzey (0.00)" opacity="0.30"/>
              <ColorMapEntry color="#FACC15" quantity="0.03" label="Orta Albedo Artışı (+0.03)" opacity="0.65"/>
              <ColorMapEntry color="#F97316" quantity="0.06" label="Yüksek Albedo Artışı (+0.06)" opacity="0.80"/>
              <ColorMapEntry color="#DC2626" quantity="0.12" label="Kritik Moloz / Yıkım (+0.12+)" opacity="0.92"/>
            </ColorMap>
          </RasterSymbolizer>
        </Rule>
      </FeatureTypeStyle>
    </UserStyle>
  </NamedLayer>
</StyledLayerDescriptor>
